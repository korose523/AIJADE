using System.Diagnostics;
using System.Globalization;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json.Nodes;

using Aijade.Research.SkillBench;

namespace Aijade.Research.RqC;

// The device qualification of the P2-A control standard (experiments/plans/2026-12-01-p2-a-department-control-standard.md,
// section 1). It answers one question: does this device return the same reply, position by position, when the same request
// sequence is sent again inside one load and across reloads — and does the first call after a load differ from the later ones?
//
// The sequence is not invented here. Positions 1 to 5 are the first five requests the run itself sends, built by the run's own
// prompt builders on the run's own first trial; position 6 is a verification request built by the same builder from the bank's
// reference solution, so that the configuration's verifier template is inside the sequence rather than assumed irrelevant.
//
// Nothing is discarded. The runner's warm-up request is kept, sent once per load, and recorded in full as the load's first
// call, because that reply is what the standard measures.

/// <summary>One configuration of the qualification: a model and a verifier template.</summary>
public sealed record QualificationOptions
{
    public string Model { get; init; } = "";
    public string BaseUrl { get; init; } = "http://127.0.0.1:11500";
    public string VerifyTemplate { get; init; } = "A";
    public string Out { get; init; } = "experiments/p2-a/qualification";
    public int Loads { get; init; } = 3;
    public int Passes { get; init; } = 5;
    public int SequenceLength { get; init; } = 5;
    public string? PublicBankPath { get; init; }
    public int? NumCtx { get; init; } = 4096;
    public int? MaxReplyTokens { get; init; } = 4096;
    public int Trials { get; init; } = Preregistration.Trials;
    public int Tasks { get; init; } = Preregistration.NTasks;
    public uint Seed { get; init; } = Preregistration.Seed;
    public int TimeoutMs { get; init; } = 3_600_000;
    public int OpenSamplingRequests { get; init; } = 5;

    /// <summary>Run only the open-sampling control, writing a supplementary record beside the receipt.</summary>
    public bool OpenSamplingOnly { get; init; }

    /// <summary>Sampling seed the run hands to the server (same derivation as <see cref="RqcCliConfig.SamplingSeed"/>).</summary>
    public uint SamplingSeed => unchecked((Seed ^ 0x9E3779B9u) * 0x85EBCA6Bu);

    public string ConfigurationId => $"{Model.Replace(':', '-')}-template{VerifyTemplate}";

    public static QualificationOptions Parse(IReadOnlyList<string> argv)
    {
        var o = new QualificationOptions();
        for (var i = 0; i < argv.Count; i++)
        {
            var a = argv[i];
            string Next() => i + 1 < argv.Count ? argv[++i] : throw new ArgumentException($"Missing value for {a}");
            int Int() => int.Parse(Next(), CultureInfo.InvariantCulture);
            o = a switch
            {
                "--model" => o with { Model = Next() },
                "--ollama-base-url" => o with { BaseUrl = Next() },
                "--verify-template" => o with { VerifyTemplate = Next() },
                "--out" => o with { Out = Next() },
                "--loads" => o with { Loads = Int() },
                "--passes" => o with { Passes = Int() },
                "--sequence" => o with { SequenceLength = Int() },
                "--public-bank" => o with { PublicBankPath = Next() },
                "--num-ctx" => o with { NumCtx = Int() },
                "--max-reply-tokens" => o with { MaxReplyTokens = Int() },
                "--trials" => o with { Trials = Int() },
                "--tasks" => o with { Tasks = Int() },
                "--seed" => o with { Seed = uint.Parse(Next(), CultureInfo.InvariantCulture) },
                "--timeout-ms" => o with { TimeoutMs = Int() },
                "--open-sampling-requests" => o with { OpenSamplingRequests = Int() },
                "--open-sampling-only" => o with { OpenSamplingOnly = true },
                _ => throw new ArgumentException($"Unknown argument: {a}"),
            };
        }
        if (o.Model.Length == 0)
            throw new ArgumentException("--model is required");
        if (o.VerifyTemplate is not ("A" or "B"))
            throw new ArgumentException("--verify-template must be A or B");
        if (o.Loads < 2 || o.Passes < 2 || o.SequenceLength < 1)
            throw new ArgumentException("--loads and --passes must be at least 2 and --sequence at least 1");
        return o;
    }
}

/// <summary>One request of the qualification, with the reply the server gave.</summary>
public sealed record QualificationCall(int Load, int Pass, int Position, string Stage, string? TaskId, string PromptSha256, int PromptChars,
    string Reply, long DurationMs, int? PromptTokens, int? ReplyTokens, string? DoneReason, bool WarmUp);

/// <summary>The reply text is what is compared; a server that returns nothing is a difference, not a missing value.</summary>
public static class Qualification
{
    public const string Schema = "aijade.p2-a.device-qualification.v1";

    public const string WarmUpPrompt = OllamaBackend.WarmUpPrompt;

    /// <summary>
    /// The open-sampling control's prompt. A one-word answer cannot diverge however open the sampling is, so the control
    /// asks for connected prose: if temperature 1 with top-k 40 and top-p 0.95 returns the same paragraph five times, the
    /// server is not sampling at all and the check would otherwise pass on a dead control.
    /// </summary>
    public const string OpenSamplingPrompt =
        "In about 120 words, explain the water cycle to a student. Write connected prose; do not use bullet points or lists.";

    /// <summary>Build the sequence: the run's first requests, then one verification request per configuration.</summary>
    public static IReadOnlyList<(string Stage, string? TaskId, string Prompt)> BuildSequence(QualificationOptions o, IReadOnlyList<BenchTask> tasks, string? reference)
    {
        var allocated = TaskAllocation.Balanced(tasks, o.Trials, o.Tasks, o.Seed);
        var first = allocated[0];
        var sequence = new List<(string, string?, string)>(o.SequenceLength + 1);
        for (var i = 0; i < o.SequenceLength; i++)
        {
            var task = first[i % first.Count];
            sequence.Add(("generation", task.Id, Backends.BuildGeneratePrompt(task, new GenerateContext(0))));
        }
        if (reference is not null)
        {
            var task = first[0];
            var prompt = o.VerifyTemplate == "B"
                ? Backends.BuildVerifyPromptB(task, reference, null, VerifierInstructions.Legacy)
                : Backends.BuildVerifyPrompt(task, reference, null, VerifierInstructions.Legacy);
            sequence.Add(("verification", task.Id, prompt));
        }
        return sequence;
    }

    public static string Sha256(string text) => Convert.ToHexStringLower(SHA256.HashData(Encoding.UTF8.GetBytes(text)));

    private sealed record Reply(string Content, long DurationMs, int? PromptTokens, int? ReplyTokens, string? DoneReason);

    private static async Task<Reply> ChatAsync(HttpClient http, QualificationOptions o, string prompt, double temperature, int? seed, int? numCtx,
        int? replyCap, int? keepAlive, CancellationToken ct)
    {
        using var cts = CancellationTokenSource.CreateLinkedTokenSource(ct);
        cts.CancelAfter(o.TimeoutMs);
        var body = new JsonObject
        {
            ["model"] = o.Model,
            ["messages"] = new JsonArray(new JsonObject { ["role"] = "user", ["content"] = prompt }),
            ["stream"] = false,
            ["options"] = new JsonObject { ["temperature"] = temperature, ["seed"] = seed ?? (int)o.SamplingSeed },
        };
        if (numCtx is { } context)
            body["options"]!["num_ctx"] = context;
        if (replyCap is { } cap)
            body["options"]!["num_predict"] = cap;
        if (temperature != 0)
        {
            body["options"]!["top_k"] = 40;
            body["options"]!["top_p"] = 0.95;
        }
        if (keepAlive is { } keep)
            body["keep_alive"] = keep;
        var clock = Stopwatch.StartNew();
        using var res = await http.PostAsync(new Uri($"{o.BaseUrl}/api/chat"),
            new StringContent(body.ToJsonString(), Encoding.UTF8, "application/json"), cts.Token).ConfigureAwait(false);
        var raw = await res.Content.ReadAsStringAsync(cts.Token).ConfigureAwait(false);
        clock.Stop();
        if (!res.IsSuccessStatusCode)
            throw new InvalidOperationException($"The server answered HTTP {(int)res.StatusCode} for a {prompt.Length}-character request: {raw[..Math.Min(300, raw.Length)]}");
        var data = JsonNode.Parse(raw)?.AsObject() ?? throw new InvalidOperationException("The server returned no JSON object.");
        return new Reply(
            data["message"]?["content"]?.GetValue<string>() ?? "",
            clock.ElapsedMilliseconds,
            data["prompt_eval_count"]?.GetValue<int>(),
            data["eval_count"]?.GetValue<int>(),
            data["done_reason"]?.GetValue<string>());
    }

    /// <summary>Unload the model and confirm from the server that nothing is resident.</summary>
    private static async Task<JsonArray> UnloadAsync(HttpClient http, QualificationOptions o, CancellationToken ct)
    {
        using (var cts = CancellationTokenSource.CreateLinkedTokenSource(ct))
        {
            cts.CancelAfter(120_000);
            var body = new JsonObject { ["model"] = o.Model, ["keep_alive"] = 0, ["prompt"] = "" };
            using var res = await http.PostAsync(new Uri($"{o.BaseUrl}/api/generate"),
                new StringContent(body.ToJsonString(), Encoding.UTF8, "application/json"), cts.Token).ConfigureAwait(false);
            if (!res.IsSuccessStatusCode)
                throw new InvalidOperationException($"The unload request failed with HTTP {(int)res.StatusCode}.");
        }
        using var listCts = CancellationTokenSource.CreateLinkedTokenSource(ct);
        listCts.CancelAfter(30_000);
        var ps = await http.GetFromJsonAsync<JsonObject>(new Uri($"{o.BaseUrl}/api/ps"), listCts.Token).ConfigureAwait(false);
        return ps?["models"] as JsonArray ?? [];
    }

    public static async Task<(string Dir, JsonObject Receipt, bool Pass)> RunAsync(QualificationOptions o, HttpClient? http = null, TextWriter? log = null,
        CancellationToken ct = default)
    {
        using var owned = http is null ? new HttpClient { Timeout = Timeout.InfiniteTimeSpan } : null;
        var client = http ?? owned!;
        var dir = Path.GetFullPath(Path.Combine(o.Out, o.ConfigurationId));
        Directory.CreateDirectory(dir);

        IReadOnlyList<BenchTask> tasks;
        string? reference = null;
        string? bankSha = null;
        if (o.PublicBankPath is { } bankPath)
        {
            var bank = PublicBenchBank.Load(bankPath);
            bankSha = bank.ManifestSha256;
            tasks = bank.Entries.Select(e => bank.ReadTask(e.TaskId)).ToArray();
            reference = bank.ReadReference(bank.Entries[0].TaskId);
        }
        else
        {
            tasks = Bench.Tasks;
            reference = Bench.ReferenceSolutions.GetValueOrDefault(Bench.Tasks[0].Id);
        }

        var sequence = BuildSequence(o, tasks, reference);
        var calls = new List<QualificationCall>();
        var unloads = new List<JsonArray>();
        var callsPath = Path.Combine(dir, "calls.jsonl");
        await using var writer = new StreamWriter(callsPath, false, new UTF8Encoding(false));

        void Record(QualificationCall call)
        {
            calls.Add(call);
            writer.WriteLine(new JsonObject
            {
                ["load"] = call.Load, ["pass"] = call.Pass, ["position"] = call.Position, ["stage"] = call.Stage,
                ["taskId"] = call.TaskId, ["promptSha256"] = call.PromptSha256, ["promptChars"] = call.PromptChars,
                ["reply"] = call.Reply, ["durationMs"] = call.DurationMs, ["promptTokens"] = call.PromptTokens,
                ["replyTokens"] = call.ReplyTokens, ["doneReason"] = call.DoneReason, ["warmUp"] = call.WarmUp,
            }.ToJsonString());
            writer.Flush();
        }

        var version = await OllamaBackend.VersionAsync(client, o.BaseUrl, ct).ConfigureAwait(false);
        var digest = await OllamaBackend.DigestAsync(client, o.BaseUrl, o.Model, ct).ConfigureAwait(false);
        log?.WriteLine($"[qualification] {o.ConfigurationId}  server {version ?? "?"}  digest {digest ?? "?"}  sequence {sequence.Count} positions");

        if (o.OpenSamplingOnly)
        {
            // A supplementary record: the control alone, with the seed varying per request, written beside the receipt so
            // that the reading which first passed on a fixed seed is not the only one on file.
            await UnloadAsync(client, o, ct).ConfigureAwait(false);
            var only = new JsonArray();
            var distinct = new HashSet<string>(StringComparer.Ordinal);
            for (var i = 0; i < o.OpenSamplingRequests; i++)
            {
                var seed = (int)(o.SamplingSeed + (uint)i * 7919u);
                var reply = await ChatAsync(client, o, OpenSamplingPrompt, 1, seed, 32_768, o.MaxReplyTokens, null, ct).ConfigureAwait(false);
                distinct.Add(reply.Content);
                only.Add(new JsonObject { ["seed"] = seed, ["reply"] = reply.Content, ["chars"] = reply.Content.Length, ["durationMs"] = reply.DurationMs });
                log?.WriteLine($"  open-sampling {i + 1}/{o.OpenSamplingRequests} seed {seed} {reply.Content.Length} chars {reply.DurationMs} ms");
            }
            await UnloadAsync(client, o, ct).ConfigureAwait(false);
            var doc = new JsonObject
            {
                ["schema"] = "aijade.p2-a.open-sampling.v1",
                ["model"] = o.Model, ["serverVersion"] = version, ["modelDigest"] = digest,
                ["temperature"] = 1, ["topK"] = 40, ["topP"] = 0.95, ["numCtx"] = 32_768, ["warmUp"] = false,
                ["promptSha256"] = Sha256(OpenSamplingPrompt), ["requests"] = o.OpenSamplingRequests,
                ["seedBase"] = o.SamplingSeed, ["seedRule"] = "base + i * 7919",
                ["replies"] = only, ["distinctReplies"] = distinct.Count, ["passed"] = distinct.Count > 1,
                ["gitHash"] = RqcRunner.GitHash(),
                ["at"] = DateTimeOffset.UtcNow.ToString("O", CultureInfo.InvariantCulture),
            };
            await File.WriteAllTextAsync(Path.Combine(dir, "open-sampling.json"), doc.ToJsonString(new System.Text.Json.JsonSerializerOptions { WriteIndented = true }) + "\n", ct).ConfigureAwait(false);
            return (dir, doc, distinct.Count > 1);
        }

        for (var load = 1; load <= o.Loads; load++)
        {
            var resident = await UnloadAsync(client, o, ct).ConfigureAwait(false);
            unloads.Add(resident);
            if (resident.Count > 0)
                throw new InvalidOperationException($"Load {load}: the server still lists {resident.Count} resident model(s) after the unload request.");
            for (var pass = 1; pass <= o.Passes; pass++)
            {
                var position = 0;
                if (pass == 1)
                {
                    // the runner's warm-up, kept: the first call after the load, recorded in full
                    var warm = await ChatAsync(client, o, WarmUpPrompt, 0, null, o.NumCtx, o.MaxReplyTokens, null, ct).ConfigureAwait(false);
                    Record(new QualificationCall(load, pass, 0, "warmup", null, Sha256(WarmUpPrompt), WarmUpPrompt.Length,
                        warm.Content, warm.DurationMs, warm.PromptTokens, warm.ReplyTokens, warm.DoneReason, true));
                    log?.WriteLine($"  load {load} pass {pass} warm-up {warm.Content.Length} chars {warm.DurationMs} ms");
                }
                foreach (var (stage, taskId, prompt) in sequence)
                {
                    position++;
                    var reply = await ChatAsync(client, o, prompt, 0, null, o.NumCtx, o.MaxReplyTokens, null, ct).ConfigureAwait(false);
                    Record(new QualificationCall(load, pass, position, stage, taskId, Sha256(prompt), prompt.Length,
                        reply.Content, reply.DurationMs, reply.PromptTokens, reply.ReplyTokens, reply.DoneReason, false));
                }
                log?.WriteLine($"  load {load} pass {pass} done");
            }
        }

        // Open-sampling control: the only passing condition is that the replies differ.
        // The seed varies per request. With one fixed seed the five requests ask the server for the same sample five
        // times, so the control measures the server's determinism rather than whether sampling is open; the substrate
        // tool's control varies its seeds for the same reason.
        var open = new List<string>();
        for (var i = 0; i < o.OpenSamplingRequests; i++)
        {
            var reply = await ChatAsync(client, o, OpenSamplingPrompt, 1, (int)(o.SamplingSeed + (uint)i * 7919u), 32_768, o.MaxReplyTokens, null, ct).ConfigureAwait(false);
            open.Add(reply.Content);
            Record(new QualificationCall(0, 0, i + 1, "open-sampling", null, Sha256(OpenSamplingPrompt), OpenSamplingPrompt.Length,
                reply.Content, reply.DurationMs, reply.PromptTokens, reply.ReplyTokens, reply.DoneReason, false));
        }
        var openDistinct = open.Distinct(StringComparer.Ordinal).Count();

        var comparison = Compare(calls, o);
        var passed = comparison["withinLoad"]!["identical"]!.GetValue<bool>()
            && comparison["acrossLoads"]!["identical"]!.GetValue<bool>()
            && openDistinct > 1;

        var receipt = new JsonObject
        {
            ["schema"] = Schema,
            ["configuration"] = new JsonObject
            {
                ["model"] = o.Model, ["verifyTemplate"] = o.VerifyTemplate, ["baseUrl"] = o.BaseUrl,
                ["temperature"] = 0, ["samplingSeed"] = o.SamplingSeed, ["numCtx"] = o.NumCtx, ["maxReplyTokens"] = o.MaxReplyTokens,
                ["trials"] = o.Trials, ["tasks"] = o.Tasks, ["seed"] = o.Seed,
                ["publicBankManifestSha256"] = bankSha, ["sequenceLength"] = sequence.Count,
            },
            ["server"] = new JsonObject
            {
                ["version"] = version, ["modelDigest"] = digest,
                ["environment"] = new JsonObject(Environment.GetEnvironmentVariables().Cast<System.Collections.DictionaryEntry>()
                    .Where(e => (e.Key as string)?.StartsWith("OLLAMA_", StringComparison.Ordinal) == true)
                    .OrderBy(e => (string)e.Key, StringComparer.Ordinal)
                    .Select(e => new KeyValuePair<string, JsonNode?>((string)e.Key, JsonValue.Create(e.Value?.ToString())))),
            },
            ["sequence"] = new JsonArray(sequence.Select((s, i) => (JsonNode)new JsonObject
            {
                ["position"] = i + 1, ["stage"] = s.Stage, ["taskId"] = s.TaskId, ["promptSha256"] = Sha256(s.Prompt), ["promptChars"] = s.Prompt.Length,
            }).ToArray()),
            ["loads"] = new JsonArray(unloads.Select((u, i) => (JsonNode)new JsonObject
            {
                ["load"] = i + 1, ["residentAfterUnload"] = u.Count,
            }).ToArray()),
            ["calls"] = calls.Count,
            ["comparison"] = comparison,
            ["openSampling"] = new JsonObject
            {
                ["requests"] = o.OpenSamplingRequests, ["distinctReplies"] = openDistinct,
                ["passed"] = openDistinct > 1,
                ["note"] = "temperature 1, top-k 40, top-p 0.95, no warm-up, connected prose; the only passing condition is that the replies are not all identical",
                ["promptSha256"] = Sha256(OpenSamplingPrompt),
                ["replies"] = new JsonArray(open.Select(r => (JsonNode)JsonValue.Create(r)!).ToArray()),
            },
            ["verdict"] = passed ? "PASS" : "FAIL",
            ["gitHash"] = RqcRunner.GitHash(),
            ["startedAt"] = DateTimeOffset.UtcNow.ToString("O", CultureInfo.InvariantCulture),
        };
        await File.WriteAllTextAsync(Path.Combine(dir, "receipt.json"), receipt.ToJsonString(new System.Text.Json.JsonSerializerOptions { WriteIndented = true }) + "\n", ct).ConfigureAwait(false);
        return (dir, receipt, passed);
    }

    /// <summary>
    /// Item 3 and item 7 of the standard: passes 2 to 5 must be identical position by position inside a load, and the same
    /// positions must be identical across loads. The first call of a load is reported apart, because a difference there is the
    /// object of measurement rather than a device defect (item 4).
    /// </summary>
    public static JsonObject Compare(IReadOnlyList<QualificationCall> calls, QualificationOptions o)
    {
        string? Reply(int load, int pass, int position) =>
            calls.FirstOrDefault(c => c.Load == load && c.Pass == pass && c.Position == position)?.Reply;

        // One entry per position, not per (load, pass, position): pass 2 occurs once per load, so the raw projection would
        // compare every position three times and report three times the positions and the first-call differences.
        var positions = calls.Where(c => c.Pass == 2).Select(c => c.Position).Distinct().Order().ToList();
        var withinLoad = new JsonArray();
        var withinIdentical = true;
        for (var load = 1; load <= o.Loads; load++)
        {
            var differing = new JsonArray();
            foreach (var position in positions)
            {
                var baseline = Reply(load, 2, position);
                for (var pass = 3; pass <= o.Passes; pass++)
                    if (Reply(load, pass, position) != baseline)
                        differing.Add(new JsonObject { ["position"] = position, ["pass"] = pass });
            }
            if (differing.Count > 0)
                withinIdentical = false;
            withinLoad.Add(new JsonObject { ["load"] = load, ["positions"] = positions.Count, ["differing"] = differing.Count, ["first"] = differing.FirstOrDefault()?.DeepClone() });
        }

        var across = new JsonArray();
        var acrossIdentical = true;
        foreach (var position in positions)
        {
            for (var pass = 2; pass <= o.Passes; pass++)
            {
                var baseline = Reply(1, pass, position);
                for (var load = 2; load <= o.Loads; load++)
                    if (Reply(load, pass, position) != baseline)
                    {
                        acrossIdentical = false;
                        across.Add(new JsonObject { ["position"] = position, ["pass"] = pass, ["load"] = load });
                    }
            }
        }

        // The first call of a load: pass 1 against pass 2 at the same position, and the warm-up across loads.
        var firstCall = new JsonArray();
        var firstCallDifferences = 0;
        foreach (var position in positions.Where(p => p > 0))
            for (var load = 1; load <= o.Loads; load++)
            {
                var cold = Reply(load, 1, position);
                var warm = Reply(load, 2, position);
                if (cold == warm)
                    continue;
                firstCallDifferences++;
                firstCall.Add(new JsonObject { ["load"] = load, ["position"] = position, ["stage"] = calls.First(c => c.Load == load && c.Pass == 1 && c.Position == position).Stage });
            }
        var warmUps = calls.Where(c => c.WarmUp).OrderBy(c => c.Load).Select(c => c.Reply).ToList();
        var warmUpIdentical = warmUps.Distinct(StringComparer.Ordinal).Count() == 1;

        var strict = acrossIdentical && warmUpIdentical;
        return new JsonObject
        {
            ["withinLoad"] = new JsonObject { ["identical"] = withinIdentical, ["perLoad"] = withinLoad },
            ["acrossLoads"] = new JsonObject { ["identical"] = acrossIdentical, ["differing"] = across.Count, ["first"] = across.FirstOrDefault()?.DeepClone() },
            ["firstCall"] = new JsonObject
            {
                ["differences"] = firstCallDifferences, ["positions"] = firstCall,
                ["warmUpReplies"] = new JsonArray(warmUps.Select(r => (JsonNode)JsonValue.Create(r)!).ToArray()),
                ["warmUpIdenticalAcrossLoads"] = warmUpIdentical,
                ["note"] = "item 4: a first call that differs from later ones is the object of measurement; it is counted here and does not fail the check on its own",
            },
            ["strictReading"] = new JsonObject
            {
                ["identical"] = strict,
                ["note"] = "passes 2 to 5 across loads plus the warm-up reply across loads; reported beside the item-7 reading, which is the one that decides",
            },
        };
    }
}
