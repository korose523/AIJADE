using System.Diagnostics;
using System.Globalization;
using System.Text;
using System.Text.Json.Nodes;

using Aijade.Research.SkillBench;

namespace Aijade.Research.RqC;

// Stage 2 of the P2-A plan: the difficulty pilot. Generation only, no verifier. On every ported task the main model
// generates one candidate at temperature 0 and candidates at two higher temperatures with fixed seeds, and the oracle
// alone decides whether each candidate is usable. The stage exists to measure two things the later stages need: how often
// the first candidate is usable, and how often distinct candidates arise at the higher temperatures.
//
// It is resumable: a task whose row is already in pilot.jsonl is not generated again, so a stopped run continues where it
// stopped without repeating a request.

public sealed record PilotOptions
{
    public string Model { get; init; } = "";
    public string BaseUrl { get; init; } = "http://127.0.0.1:11500";
    public string Out { get; init; } = "experiments/p2-a/difficulty-pilot";
    public string? PublicBankPath { get; init; }
    public IReadOnlyList<double> Temperatures { get; init; } = [0, 0.4, 0.8];
    public uint Seed { get; init; } = Preregistration.Seed;
    public int? NumCtx { get; init; } = 4096;
    public int? MaxReplyTokens { get; init; } = 4096;
    public int TimeoutMs { get; init; } = 3_600_000;
    public int? Limit { get; init; }

    public static PilotOptions Parse(IReadOnlyList<string> argv)
    {
        var o = new PilotOptions();
        for (var i = 0; i < argv.Count; i++)
        {
            var a = argv[i];
            string Next() => i + 1 < argv.Count ? argv[++i] : throw new ArgumentException($"Missing value for {a}");
            int Int() => int.Parse(Next(), CultureInfo.InvariantCulture);
            o = a switch
            {
                "--model" => o with { Model = Next() },
                "--ollama-base-url" => o with { BaseUrl = Next() },
                "--out" => o with { Out = Next() },
                "--public-bank" => o with { PublicBankPath = Next() },
                "--temperatures" => o with { Temperatures = Next().Split(',').Select(t => double.Parse(t, CultureInfo.InvariantCulture)).ToArray() },
                "--seed" => o with { Seed = uint.Parse(Next(), CultureInfo.InvariantCulture) },
                "--num-ctx" => o with { NumCtx = Int() },
                "--max-reply-tokens" => o with { MaxReplyTokens = Int() },
                "--timeout-ms" => o with { TimeoutMs = Int() },
                "--limit" => o with { Limit = Int() },
                _ => throw new ArgumentException($"Unknown argument: {a}"),
            };
        }
        if (o.Model.Length == 0)
            throw new ArgumentException("--model is required");
        if (o.Temperatures.Count == 0 || o.Temperatures.Any(t => t is < 0 or > 2))
            throw new ArgumentException("--temperatures must list values between 0 and 2");
        return o;
    }
}

public static class Pilot
{
    public const string Schema = "aijade.p2-a.difficulty-pilot.v1";

    private sealed record Reply(string Content, long DurationMs, int? PromptTokens, int? ReplyTokens, string? DoneReason);

    private static async Task<Reply> ChatAsync(HttpClient http, PilotOptions o, string prompt, double temperature, uint seed, CancellationToken ct)
    {
        using var cts = CancellationTokenSource.CreateLinkedTokenSource(ct);
        cts.CancelAfter(o.TimeoutMs);
        var body = new JsonObject
        {
            ["model"] = o.Model,
            ["messages"] = new JsonArray(new JsonObject { ["role"] = "user", ["content"] = prompt }),
            ["stream"] = false,
            ["options"] = new JsonObject { ["temperature"] = temperature, ["seed"] = seed },
        };
        if (o.NumCtx is { } context)
            body["options"]!["num_ctx"] = context;
        if (o.MaxReplyTokens is { } cap)
            body["options"]!["num_predict"] = cap;
        var clock = Stopwatch.StartNew();
        using var res = await http.PostAsync(new Uri($"{o.BaseUrl}/api/chat"),
            new StringContent(body.ToJsonString(), Encoding.UTF8, "application/json"), cts.Token).ConfigureAwait(false);
        var raw = await res.Content.ReadAsStringAsync(cts.Token).ConfigureAwait(false);
        clock.Stop();
        if (!res.IsSuccessStatusCode)
            throw new InvalidOperationException($"The server answered HTTP {(int)res.StatusCode}: {raw[..Math.Min(300, raw.Length)]}");
        var data = JsonNode.Parse(raw)?.AsObject() ?? throw new InvalidOperationException("The server returned no JSON object.");
        return new Reply(data["message"]?["content"]?.GetValue<string>() ?? "", clock.ElapsedMilliseconds,
            data["prompt_eval_count"]?.GetValue<int>(), data["eval_count"]?.GetValue<int>(), data["done_reason"]?.GetValue<string>());
    }

    public static async Task<(string Dir, JsonObject Summary)> RunAsync(PilotOptions o, HttpClient? http = null, TextWriter? log = null, CancellationToken ct = default)
    {
        using var owned = http is null ? new HttpClient { Timeout = Timeout.InfiniteTimeSpan } : null;
        var client = http ?? owned!;
        var dir = Path.GetFullPath(o.Out);
        Directory.CreateDirectory(dir);

        IReadOnlyList<BenchTask> tasks;
        string? bankSha = null;
        if (o.PublicBankPath is { } bankPath)
        {
            var bank = PublicBenchBank.Load(bankPath);
            bankSha = bank.ManifestSha256;
            tasks = bank.Entries.Select(e => bank.ReadTask(e.TaskId)).ToArray();
        }
        else
        {
            tasks = Bench.Tasks;
        }

        var rowsPath = Path.Combine(dir, "pilot.jsonl");
        var done = new HashSet<string>(StringComparer.Ordinal);
        if (File.Exists(rowsPath))
            foreach (var line in File.ReadLines(rowsPath))
                if (line.Length > 0 && JsonNode.Parse(line)?["taskId"]?.GetValue<string>() is { } id)
                    done.Add(id);
        var pending = tasks.Where(t => !done.Contains(t.Id)).ToList();
        if (o.Limit is { } limit)
            pending = pending.Take(limit).ToList();
        log?.WriteLine($"[pilot] {tasks.Count} tasks, {done.Count} already recorded, {pending.Count} to generate, temperatures {string.Join(", ", o.Temperatures.Select(t => t.ToString(CultureInfo.InvariantCulture)))}");

        var sandbox = new Sandbox();
        var version = await OllamaBackend.VersionAsync(client, o.BaseUrl, ct).ConfigureAwait(false);
        var digest = await OllamaBackend.DigestAsync(client, o.BaseUrl, o.Model, ct).ConfigureAwait(false);
        var clock = Stopwatch.StartNew();
        var generated = 0;

        await using (var writer = new StreamWriter(rowsPath, true, new UTF8Encoding(false)))
        {
            foreach (var task in pending)
            {
                var prompt = Backends.BuildGeneratePrompt(task, new GenerateContext(0));
                var candidates = new JsonArray();
                var usable = new JsonArray();
                var hashes = new List<string>();
                foreach (var temperature in o.Temperatures)
                {
                    var seed = unchecked(o.Seed ^ (uint)Math.Round(temperature * 1000) * 2654435761u);
                    var reply = await ChatAsync(client, o, prompt, temperature, seed, ct).ConfigureAwait(false);
                    var code = Bench.ExtractCodeBlock(reply.Content) ?? reply.Content;
                    var verdict = sandbox.RunTask(code, task);
                    hashes.Add(Convert.ToHexStringLower(System.Security.Cryptography.SHA256.HashData(Encoding.UTF8.GetBytes(code))));
                    candidates.Add(new JsonObject
                    {
                        ["temperature"] = temperature, ["seed"] = seed,
                        ["codeSha256"] = hashes[^1], ["codeChars"] = code.Length, ["code"] = code,
                        ["replyChars"] = reply.Content.Length, ["durationMs"] = reply.DurationMs,
                        ["promptTokens"] = reply.PromptTokens, ["replyTokens"] = reply.ReplyTokens, ["doneReason"] = reply.DoneReason,
                    });
                    usable.Add(verdict.Ok);
                    generated++;
                    log?.WriteLine($"[pilot] {task.Id} T={temperature.ToString(CultureInfo.InvariantCulture)} usable={verdict.Ok} {(verdict.Ok ? "" : verdict.Error)} {reply.DurationMs} ms");
                }
                writer.WriteLine(new JsonObject
                {
                    ["taskId"] = task.Id,
                    ["caseCount"] = task.Tests.Count,
                    ["promptSha256"] = Convert.ToHexStringLower(System.Security.Cryptography.SHA256.HashData(Encoding.UTF8.GetBytes(prompt))),
                    ["temperatures"] = new JsonArray(o.Temperatures.Select(t => (JsonNode)JsonValue.Create(t)!).ToArray()),
                    ["usable"] = usable,
                    ["distinctCandidates"] = hashes.Distinct(StringComparer.Ordinal).Count(),
                    ["candidates"] = candidates,
                }.ToJsonString());
                writer.Flush();
                if (generated % 30 == 0)
                    log?.WriteLine($"[progress] {generated} generations  {clock.Elapsed.TotalMinutes:F1} min  {generated / clock.Elapsed.TotalSeconds:F2}/s");
            }
        }

        // Summary over every row on disk, not only this session's.
        var all = File.ReadLines(rowsPath).Where(l => l.Length > 0).Select(l => JsonNode.Parse(l)!.AsObject()).ToList();
        var perTemperature = new JsonArray();
        for (var i = 0; i < o.Temperatures.Count; i++)
        {
            var usable = all.Count(r => r["usable"]![i]!.GetValue<bool>());
            perTemperature.Add(new JsonObject
            {
                ["temperature"] = o.Temperatures[i], ["tasks"] = all.Count, ["usable"] = usable,
                ["usableShare"] = all.Count == 0 ? null : (double)usable / all.Count,
            });
        }
        var summary = new JsonObject
        {
            ["schema"] = Schema,
            ["model"] = o.Model, ["serverVersion"] = version, ["modelDigest"] = digest,
            ["publicBankManifestSha256"] = bankSha,
            ["temperatures"] = new JsonArray(o.Temperatures.Select(t => (JsonNode)JsonValue.Create(t)!).ToArray()),
            ["seed"] = o.Seed, ["numCtx"] = o.NumCtx, ["maxReplyTokens"] = o.MaxReplyTokens,
            ["tasksRecorded"] = all.Count, ["tasksInBank"] = tasks.Count,
            ["generations"] = all.Count * o.Temperatures.Count,
            ["perTemperature"] = perTemperature,
            ["allUsable"] = all.Count(r => r["usable"]!.AsArray().All(v => v!.GetValue<bool>())),
            ["noneUsable"] = all.Count(r => r["usable"]!.AsArray().All(v => !v!.GetValue<bool>())),
            ["distinctCandidateHistogram"] = new JsonObject(all.GroupBy(r => r["distinctCandidates"]!.GetValue<int>())
                .OrderBy(g => g.Key).Select(g => new KeyValuePair<string, JsonNode?>(g.Key.ToString(CultureInfo.InvariantCulture), g.Count()))),
            ["gitHash"] = RqcRunner.GitHash(),
            ["finishedAt"] = DateTimeOffset.UtcNow.ToString("O", CultureInfo.InvariantCulture),
        };
        await File.WriteAllTextAsync(Path.Combine(dir, "summary.json"), summary.ToJsonString(new System.Text.Json.JsonSerializerOptions { WriteIndented = true }) + "\n", ct).ConfigureAwait(false);
        return (dir, summary);
    }
}
