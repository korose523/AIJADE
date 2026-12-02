using System.Diagnostics;
using System.Globalization;
using System.Text.Json;
using System.Text.Json.Nodes;

using Aijade.Core.Js;
using Aijade.Research.SkillBench;
using Aijade.Research.Statistics;

namespace Aijade.Research.RqC;

// One RQ-C run writes
// <out>/<runId>/{trials.jsonl, summary.json}, stamped with the run fingerprint and git commit.

public enum RqcBackendKind
{
    Mock,
    Ollama,
}

/// <summary>Run configuration; defaults are the protocol fixed before the runs (<see cref="Preregistration"/>). The Ollama timeout is infrastructure, not part of the fingerprint.</summary>
public sealed record RqcCliConfig
{
    public int Trials { get; init; } = Preregistration.Trials;
    public uint Seed { get; init; } = Preregistration.Seed;
    public RqcBackendKind Backend { get; init; } = RqcBackendKind.Mock;
    public string? Model { get; init; }
    public int Rounds { get; init; } = Preregistration.Rounds;
    public double PCorrect { get; init; } = 0.5;
    public int Tasks { get; init; } = Preregistration.NTasks;
    public string Out { get; init; } = "experiments/rq-c";
    public double PruneThreshold { get; init; } = Preregistration.PruneThreshold;
    public int PruneMinCalls { get; init; } = Preregistration.PruneMinCalls;
    public string OllamaBaseUrl { get; init; } = "http://localhost:11434";
    public int? TimeoutMs { get; init; }
    public bool Overwrite { get; init; }

    /// <summary>
    /// Send one discarded request before the run so the model is loaded (author decision, 2026-10-09): on Ollama the first
    /// greedy request after a model load differs from every later one. Infrastructure, not part of the fingerprint.
    /// </summary>
    public bool WarmUp { get; init; } = true;

    /// <summary>
    /// Also write candidates.jsonl: per step, the executed code, the raw generation and the self-verification rationale, so that
    /// every verdict can be re-checked offline (e.g. in another sandbox). Diagnostic output, not part of the fingerprint.
    /// </summary>
    public bool SaveCandidates { get; init; }

    /// <summary>
    /// Sampling temperature. The pre-registered design is greedy decoding (0); any other value is an exploratory
    /// sensitivity run: it enters the fingerprint and the run id, and is reported as a pre-registration deviation.
    /// </summary>
    public double Temperature { get; init; }

    /// <summary>
    /// Upper bound on the tokens of one reply (Ollama <c>num_predict</c>); none by default, as in the pre-registered runs. With
    /// context shifting a model can generate without end under greedy decoding; a reply that reaches the bound counts as no
    /// answer, like a repetition abort. It enters the fingerprint (but not the run id) when set.
    /// </summary>
    public int? MaxReplyTokens { get; init; }

    /// <summary>
    /// Read the last explicit "verdict: PASS|FAIL" of a verifier reply that does not begin with PASS or FAIL (the pre-registered
    /// rule counts such a reply as FAIL). Replies that begin with PASS or FAIL are read as before. Off by default; it enters
    /// the fingerprint (but not the run id) when set.
    /// </summary>
    public bool VerdictFallback { get; init; }

    /// <summary>
    /// Context window sent to Ollama (<c>num_ctx</c>); none by default, which on the Ollama 0.35 host of the earlier runs meant
    /// 4096. Newer servers load a model's full native context instead (131072 for Llama 3.1), so a run on such a server sets
    /// it explicitly. It enters the fingerprint (but not the run id) when set.
    /// </summary>
    public int? NumCtx { get; init; }

    /// <summary>
    /// Verifier prompt: "A" is the pre-registered one, "B" the alternative of the prompt-template control. B enters the
    /// fingerprint (but not the run id).
    /// </summary>
    public string VerifyTemplate { get; init; } = "A";

    /// <summary>
    /// candidates.jsonl of an interrupted run with the same configuration: its generations and self-verification replies are
    /// replayed before the live backend takes over. Infrastructure (reported in the summary), not part of the fingerprint.
    /// </summary>
    public string? ResumeFrom { get; init; }

    public string? PublicBankPath { get; init; }

    /// <summary>
    /// Stage 4's selection: a file of task ids, one per line. The run then draws its balanced allocation from those tasks
    /// only, which is what makes N = 73 the number the estimates are computed on. The file's SHA-256 enters the fingerprint,
    /// because a different task set is a different experiment.
    /// </summary>
    public string? TaskIdsPath { get; init; }
    public string? TaskIdsSha256 { get; init; }
    public string? PublicBankManifestSha256 { get; init; }
    public string? RequestPolicyPath { get; init; }
    public string? RequestPolicySha256 { get; init; }

    /// <summary>
    /// Negative control: the generator never sees the feedback (each task's first generation is returned for every later
    /// attempt), so neither factor has a causal path to the outcome and the degeneracy guard must call the run a
    /// constructive zero. A different experiment: it enters the fingerprint and the run id.
    /// </summary>
    public bool Inert { get; init; }

    public string RunId => $"rq-c-s{Seed}-{WireName.Of(Backend)}-t{Trials}-r{Rounds}" + (Temperature != 0 ? $"-T{JsFormat.Number(Temperature)}" : "") + (Inert ? "-INERT" : "")
        + (PublicBankPath is null ? "" : $"-bank-{(PublicBankManifestSha256 ?? PublicBenchBank.FileSha256(PublicBankPath))[..12]}")
        + (TaskIdsPath is null ? "" : $"-sel-{(TaskIdsSha256 ?? PublicBenchBank.FileSha256(TaskIdsPath))[..12]}")
        + (RequestPolicyPath is null ? "" : $"-policy-{(RequestPolicySha256 ?? PublicBenchBank.FileSha256(RequestPolicyPath))[..12]}");

    internal RqcCliConfig PinPublicBank()
    {
        var pinned = this;
        if (TaskIdsPath is not null)
        {
            var selected = PublicBenchBank.FileSha256(TaskIdsPath);
            if (TaskIdsSha256 is not null && TaskIdsSha256 != selected)
                throw new InvalidDataException("The task selection changed after configuration.");
            pinned = pinned with { TaskIdsPath = Path.GetFullPath(TaskIdsPath), TaskIdsSha256 = selected };
        }
        if (PublicBankPath is null && RequestPolicyPath is null)return pinned;
        var digest = PublicBankPath is null ? null : PublicBenchBank.FileSha256(PublicBankPath);
        if (PublicBankManifestSha256 is not null && PublicBankManifestSha256 != digest)
            throw new InvalidDataException("The public-bank manifest changed after configuration.");
        var policy = RequestPolicyPath is null ? null : PublicBenchBank.FileSha256(RequestPolicyPath);
        if (RequestPolicySha256 is not null && RequestPolicySha256 != policy)
            throw new InvalidDataException("The request policy changed after configuration.");
        return pinned with { PublicBankPath = PublicBankPath is null ? null : Path.GetFullPath(PublicBankPath), PublicBankManifestSha256 = digest,
            RequestPolicyPath = RequestPolicyPath is null ? null : Path.GetFullPath(RequestPolicyPath), RequestPolicySha256 = policy };
    }

    /// <summary>Parse the CLI flags; unknown flags and missing values are errors.</summary>
    public static RqcCliConfig Parse(IReadOnlyList<string> argv)
    {
        var cfg = new RqcCliConfig();
        for (var i = 0; i < argv.Count; i++)
        {
            var a = argv[i];
            string Next() => i + 1 < argv.Count ? argv[++i] : throw new ArgumentException($"Missing value for {a}");
            int Int() => int.Parse(Next(), CultureInfo.InvariantCulture);
            double Dbl() => double.Parse(Next(), CultureInfo.InvariantCulture);
            cfg = a switch
            {
                "--trials" => cfg with { Trials = Int() },
                "--seed" => cfg with { Seed = uint.Parse(Next(), CultureInfo.InvariantCulture) },
                "--backend" => cfg with { Backend = Next() switch { "mock" => RqcBackendKind.Mock, "ollama" => RqcBackendKind.Ollama, _ => throw new ArgumentException("--backend must be 'mock' or 'ollama'") } },
                "--model" => cfg with { Model = Next() },
                "--rounds" => cfg with { Rounds = Int() },
                "--p-correct" => cfg with { PCorrect = Dbl() },
                "--tasks" => cfg with { Tasks = Int() },
                "--out" => cfg with { Out = Next() },
                "--prune-threshold" => cfg with { PruneThreshold = Dbl() },
                "--min-calls" => cfg with { PruneMinCalls = Int() },
                "--ollama-base-url" => cfg with { OllamaBaseUrl = Next() },
                "--timeout-ms" => cfg with { TimeoutMs = Int() },
                "--overwrite" => cfg with { Overwrite = true },
                "--no-warmup" => cfg with { WarmUp = false },
                "--save-candidates" => cfg with { SaveCandidates = true },
                "--temperature" => cfg with { Temperature = Dbl() },
                "--resume-from" => cfg with { ResumeFrom = Next() },
                "--inert" => cfg with { Inert = true },
                "--max-reply-tokens" => cfg with { MaxReplyTokens = Int() },
                "--verdict-fallback" => cfg with { VerdictFallback = true },
                "--num-ctx" => cfg with { NumCtx = Int() },
                "--verify-template" => cfg with { VerifyTemplate = Next() },
                "--public-bank" => cfg with { PublicBankPath = Next() },
                "--task-ids" => cfg with { TaskIdsPath = Next() },
                "--request-policy" => cfg with { RequestPolicyPath = Next() },
                _ => throw new ArgumentException($"Unknown argument: {a}"),
            };
        }
        if (cfg.Backend == RqcBackendKind.Ollama && cfg.Model is null)
            throw new ArgumentException("--backend ollama requires --model");
        if (cfg.TimeoutMs is <= 0)
            throw new ArgumentException("--timeout-ms must be a positive integer");
        if (cfg.MaxReplyTokens is <= 0)
            throw new ArgumentException("--max-reply-tokens must be a positive integer");
        if (cfg.VerifyTemplate is not ("A" or "B"))
            throw new ArgumentException("--verify-template must be A or B");
        if (cfg.VerifyTemplate == "B" && cfg.Backend != RqcBackendKind.Ollama)
            throw new ArgumentException("--verify-template applies to the ollama backend only");
        if (cfg.NumCtx is <= 0)
            throw new ArgumentException("--num-ctx must be a positive integer");
        if (cfg.NumCtx is not null && cfg.Backend != RqcBackendKind.Ollama)
            throw new ArgumentException("--num-ctx applies to the ollama backend only");
        if (cfg.VerdictFallback && cfg.Backend != RqcBackendKind.Ollama)
            throw new ArgumentException("--verdict-fallback applies to the ollama backend only");
        if (cfg.MaxReplyTokens is not null && cfg.Backend != RqcBackendKind.Ollama)
            throw new ArgumentException("--max-reply-tokens applies to the ollama backend only");
        if (cfg.Temperature is < 0 or > 2)
            throw new ArgumentException("--temperature must be between 0 and 2");
        if (cfg.Temperature != 0 && cfg.Backend != RqcBackendKind.Ollama)
            throw new ArgumentException("--temperature applies to the ollama backend only");
        return cfg.PinPublicBank();
    }

    internal JsonObject ConfigJson()
    {
        var c = new JsonObject
        {
            ["trials"] = Trials,
            ["seed"] = Seed,
            ["backend"] = WireName.Of(Backend),
            ["model"] = Model,
            ["rounds"] = Rounds,
            ["pCorrect"] = PCorrect,
            ["tasks"] = Tasks,
            ["pruneThreshold"] = PruneThreshold,
            ["pruneMinCalls"] = PruneMinCalls,
            ["domain"] = "executable",
        };
        // Greedy runs keep the base fingerprint; a sampled run is a different experiment.
        if (Temperature != 0)
            c["temperature"] = Temperature;
        if (Inert)
            c["inert"] = true;
        if (MaxReplyTokens is { } m)
            c["maxReplyTokens"] = m;
        if (VerdictFallback)
            c["verdictFallback"] = true;
        if (NumCtx is { } ctx)
            c["numCtx"] = ctx;
        if (VerifyTemplate != "A")
            c["verifyTemplate"] = VerifyTemplate;
        if (TaskIdsPath is not null)
            c["taskIdsSha256"] = TaskIdsSha256 ?? PublicBenchBank.FileSha256(TaskIdsPath);
        if (PublicBankPath is not null)
        {
            c["publicBankManifestSha256"] = PublicBankManifestSha256 ?? PublicBenchBank.FileSha256(PublicBankPath);
            c["taskAllocation"] = "balanced-permutation-v1";
        }
        if (RequestPolicyPath is not null)
        {
            c["requestPolicySha256"] = RequestPolicySha256 ?? PublicBenchBank.FileSha256(RequestPolicyPath);
            if (PublicBankPath is null)
            {
                c["builtinBankManifestSha256"] = Bench.ManifestSha256;
                c["taskAllocation"] = "balanced-permutation-v1";
            }
        }
        return c;
    }

    /// <summary>FNV-1a of the design parameters serialized with keys sorted — identifies "the same experiment".</summary>
    public string Fingerprint()
    {
        var c = ConfigJson();
        var sorted = new JsonObject();
        foreach (var k in c.Select(kv => kv.Key).Order(StringComparer.Ordinal))
            sorted[k] = c[k]?.DeepClone();
        return JsFormat.Fnv1a(JsFormat.Stringify(sorted));
    }

    /// <summary>The seed handed to Ollama, derived from the master seed so a given --seed reproduces.</summary>
    public uint SamplingSeed => Backend == RqcBackendKind.Ollama ? unchecked((Seed ^ 0x9E3779B9u) * 0x85EBCA6Bu) : Seed;
}

public static class RqcRunner
{
    public const string HelpText = """
        RQ-C 2x2 harness

          --trials N        trials per condition (default 30)
          --seed N          master seed (default 42)
          --backend mock|ollama
          --model NAME      Ollama model (required for ollama)
          --rounds N        task-revisit rounds (default 5)
          --p-correct P     mock P(correct generation) (default 0.5)
          --tasks N         distinct tasks per trial (default 12)
          --out DIR         output directory (default experiments/rq-c)
          --prune-threshold P   prune precision threshold (default 0.5)
          --min-calls N     min calls before pruning (default 3)
          --ollama-base-url URL   (default http://localhost:11434)
          --timeout-ms N    per-request Ollama timeout in ms (default 120000; not part of the fingerprint)
          --overwrite       replace artifacts already in <out>/<runId> (refused by default)
          --no-warmup       skip the discarded warm-up request sent before an Ollama run
          --temperature T   sampling temperature (default 0, the pre-registered value; others are exploratory)
          --save-candidates write candidates.jsonl (code, raw generation, self-verification rationale per step)
          --resume-from F   replay the generations and verdicts in candidates.jsonl F of an interrupted run, then go live
          --max-reply-tokens N   cap one reply at N tokens (default none); a reply at the cap counts as no answer
          --verdict-fallback     read the last "verdict: PASS|FAIL" of a verifier reply that does not begin with PASS or FAIL
          --num-ctx N            context window sent to Ollama (default: the server's)
          --verify-template A|B  verifier prompt (default A, the pre-registered one)
          --public-bank FILE    public task manifest; use a balanced seeded task order
          --request-policy FILE opt-in exposure and exact request budgets for either task bank

        """;

    private static readonly string[] ArtifactNames = ["trials.jsonl", "summary.json", "candidates.jsonl", "requests.jsonl", "calls.jsonl", "incomplete-run.json", "token-counter.stderr.log", "token-counter.identity.json"];

    /// <summary>
    /// The JSON lines of an interrupted run's record. A killed run can leave its last line half written; that line is
    /// dropped. A malformed line anywhere else is an error.
    /// </summary>
    public static List<JsonObject> ReadRecord(string path)
    {
        var lines = File.ReadAllLines(path).Where(l => l.Length > 0).ToList();
        var rows = new List<JsonObject>(lines.Count);
        for (var i = 0; i < lines.Count; i++)
        {
            try
            {
                rows.Add(JsonNode.Parse(lines[i])!.AsObject());
            }
            catch (System.Text.Json.JsonException) when (i == lines.Count - 1)
            {
                // the half-written last line of a killed run
            }
        }
        return rows;
    }

    /// <summary>
    /// The code commit the run is made from: <c>AIJADE_GIT_COMMIT</c> when set (for runs from a copy that is not a git
    /// checkout, such as a remote GPU host), otherwise the current commit, or "unknown" outside a git checkout.
    /// </summary>
    public static string GitHash()
    {
        var pinned = Environment.GetEnvironmentVariable("AIJADE_GIT_COMMIT");
        if (!string.IsNullOrWhiteSpace(pinned))
            return pinned.Trim();
        try
        {
            using var p = Process.Start(new ProcessStartInfo("git", "rev-parse HEAD") { RedirectStandardOutput = true, RedirectStandardError = true, UseShellExecute = false });
            var s = p!.StandardOutput.ReadToEnd().Trim();
            p.WaitForExit();
            return p.ExitCode == 0 && s.Length > 0 ? s : "unknown";
        }
        catch (Exception e) when (e is System.ComponentModel.Win32Exception or InvalidOperationException)
        {
            return "unknown";
        }
    }

    internal static JsonObject StepJson(HarnessStep s) => new()
    {
        ["condition"] = s.Condition,
        ["trial"] = s.Trial,
        ["round"] = s.Round,
        ["taskId"] = s.TaskId,
        ["skillId"] = s.SkillId,
        ["reused"] = s.Reused,
        ["attempt"] = s.Attempt,
        ["hadEnvFeedback"] = s.HadEnvFeedback,
        ["hadSelfCritique"] = s.HadSelfCritique,
        ["regeneratedFromFailure"] = s.RegeneratedFromFailure,
        ["selfVerdict"] = s.SelfVerdictPass is { } p ? (p ? "pass" : "fail") : null,
        ["execOk"] = s.ExecOk,
        ["codeHash"] = s.Code is { } code ? JsFormat.Fnv1a(code) : null,
        ["durationMs"] = s.DurationMs,
    };

    private static void ValidateResumeBank(RqcCliConfig cfg)
    {
        if (cfg.ResumeFrom is not { } source)
            return;
        var candidates = ReadRecord(source);
        var trials = ReadRecord(Path.Combine(Path.GetDirectoryName(Path.GetFullPath(source))!, "trials.jsonl"));
        var fingerprint = cfg.Fingerprint();
        foreach (var row in candidates.Concat(trials))
        {
            if (row["requestPolicySha256"]?.GetValue<string>() != cfg.RequestPolicySha256)
                throw new InvalidDataException("The resume record has a different request policy.");
            if (cfg.RequestPolicyPath is not null && row["runFingerprint"]?.GetValue<string>() != fingerprint)
                throw new InvalidDataException("The resume record has a different policy run fingerprint.");
            if (cfg.PublicBankPath is null && cfg.RequestPolicyPath is not null
                && row["taskBankManifestSha256"]?.GetValue<string>() != Bench.ManifestSha256)
                throw new InvalidDataException("The resume record has a different original task bank.");
            var digest = row["publicBankManifestSha256"]?.GetValue<string>();
            if (cfg.PublicBankPath is not null || digest is not null)
            {
                if (digest != cfg.PublicBankManifestSha256 || row["runFingerprint"]?.GetValue<string>() != fingerprint)
                    throw new InvalidDataException("The resume record has a different public bank or run fingerprint.");
            }
        }
    }

    /// <summary>Run one experiment and write its artifacts; refuses to overwrite existing results unless asked.</summary>
    public static async Task<(string OutDir, JsonObject Summary)> RunAsync(RqcCliConfig cfg, HttpClient? http = null, TextWriter? log = null, string? gitHash = null, CancellationToken ct = default)
    {
        cfg = cfg.PinPublicBank();
        ValidateResumeBank(cfg);
        var publicBank = cfg.PublicBankPath is null ? null : PublicBenchBank.Load(cfg.PublicBankPath, cfg.PublicBankManifestSha256);
        var requestPolicy = cfg.RequestPolicyPath is null ? null : publicBank is not null
            ? PublicRequestPolicy.Load(cfg.RequestPolicyPath, publicBank, cfg.RequestPolicySha256)
            : PublicRequestPolicy.Load(cfg.RequestPolicyPath, Bench.ManifestSha256, Bench.Tasks, cfg.RequestPolicySha256);
        if (requestPolicy is not null && (cfg.MaxReplyTokens is not null || cfg.VerdictFallback
            || cfg.NumCtx is { } context && context != requestPolicy.Exposure.Scenario.ContextTokens
            || cfg.Backend == RqcBackendKind.Ollama && cfg.Model != requestPolicy.Model))
            throw new ArgumentException("The request policy supplies stage-specific caps, strict verdict parsing and its exact model/context; conflicting flags are not allowed.");
        Dictionary<string, IReadOnlyList<int>>? visibleByTask = null;
        IReadOnlyList<IReadOnlyList<BenchTask>>? allocatedTasks = null;
        if (publicBank is not null || requestPolicy is not null)
        {
            var tasks = publicBank is not null ? publicBank.Entries.Select(entry => publicBank.ReadTask(entry.TaskId)).ToArray() : Bench.Tasks;
            if (cfg.TaskIdsPath is { } idsPath)
            {
                // stage 4's selection: the allocation is drawn from these tasks only
                var ids = File.ReadAllLines(idsPath).Select(l => l.Trim()).Where(l => l.Length > 0).ToArray();
                var known = tasks.Select(t => t.Id).ToHashSet(StringComparer.Ordinal);
                var missing = ids.Where(id => !known.Contains(id)).Take(5).ToList();
                if (missing.Count > 0)
                    throw new InvalidDataException($"The selection names tasks the bank does not hold: {string.Join(", ", missing)}");
                var keep = ids.ToHashSet(StringComparer.Ordinal);
                tasks = tasks.Where(t => keep.Contains(t.Id)).ToArray();
                if (tasks.Count < cfg.Tasks)
                    throw new InvalidDataException($"The selection holds {tasks.Count} tasks, fewer than the {cfg.Tasks} slots of one trial.");
            }
            allocatedTasks = TaskAllocation.Balanced(tasks, cfg.Trials, cfg.Tasks, cfg.Seed);
            if (requestPolicy is not null)
                visibleByTask = tasks.ToDictionary(task => task.Id, task => requestPolicy.Exposure.ForTask(task), StringComparer.Ordinal);
        }
        var runFingerprint = cfg.Fingerprint();
        var outDir = Path.GetFullPath(Path.Combine(cfg.Out, cfg.RunId));
        var existing = ArtifactNames.Where(n => new FileInfo(Path.Combine(outDir, n)) is { Exists: true, Length: > 0 }).ToList();
        if (existing.Count > 0 && !cfg.Overwrite)
            throw new IOException($"{outDir} already holds {string.Join(", ", existing)}; choose another --out, or pass --overwrite to replace them");
        Directory.CreateDirectory(outDir);
        if (cfg.Overwrite)
            foreach (var name in ArtifactNames)
                File.Delete(Path.Combine(outDir, name));
        var trialsPath = Path.Combine(outDir, "trials.jsonl");

        var sandbox = new Sandbox();
        // No client-wide timeout: the per-request --timeout-ms governs (HttpClient's default of 100 s used to cut it short).
        using var ownedHttp = http is null && cfg.Backend == RqcBackendKind.Ollama ? new HttpClient { Timeout = Timeout.InfiniteTimeSpan } : null;
        var client = http ?? ownedHttp;
        using var requestBudget = requestPolicy is not null && cfg.Backend == RqcBackendKind.Ollama
            ? new RequestBudget(requestPolicy, new ExternalPromptCounter(requestPolicy, Path.Combine(outDir, "token-counter.stderr.log")),
                outDir, 4L * cfg.Trials * cfg.Rounds * cfg.Tasks) : null;
        // Every call is recorded (control standard of 1 December 2026, section 3): the request text with its SHA-256, the
        // reply in full, the stage and task, the index inside the load, how often this exact request has occurred in the
        // load, the step it belongs to, and the service's timing and token counts. The 24 November run kept verdicts and
        // step order but kept neither the request text nor per-request timing and token counts.
        StreamWriter? callLog = null;
        var callIndex = 0;
        var callOccurrences = new Dictionary<string, int>(StringComparer.Ordinal);
        var stepInFlight = 0;
        Action<OllamaCallRecord>? onCall = null;
        if (cfg.Backend == RqcBackendKind.Ollama)
        {
            callLog = new StreamWriter(Path.Combine(outDir, "calls.jsonl"), false, new System.Text.UTF8Encoding(false));
            onCall = call =>
            {
                var sha = Convert.ToHexStringLower(System.Security.Cryptography.SHA256.HashData(System.Text.Encoding.UTF8.GetBytes(call.Prompt)));
                callOccurrences[sha] = callOccurrences.GetValueOrDefault(sha) + 1;
                callLog.Write(new JsonObject
                {
                    ["step"] = stepInFlight,
                    ["load"] = 1,
                    ["callIndexInLoad"] = callIndex++,
                    ["occurrenceInLoad"] = callOccurrences[sha],
                    ["stage"] = call.Stage,
                    ["taskId"] = call.TaskId,
                    ["warmUp"] = call.WarmUp,
                    ["promptSha256"] = sha,
                    ["prompt"] = call.Prompt,
                    ["reply"] = call.Reply,
                    ["durationMs"] = call.DurationMs,
                    ["promptTokens"] = call.PromptTokens,
                    ["replyTokens"] = call.ReplyTokens,
                    ["doneReason"] = call.DoneReason,
                }.ToJsonString() + "\n");
                callLog.Flush();
            };
        }
        ILlmBackend backend = cfg.Backend == RqcBackendKind.Ollama
            ? new OllamaBackend(client!, cfg.Model!, cfg.OllamaBaseUrl, cfg.Temperature, cfg.SamplingSeed, TimeSpan.FromMilliseconds(cfg.TimeoutMs ?? 120_000), cfg.MaxReplyTokens, cfg.VerdictFallback, cfg.NumCtx, cfg.VerifyTemplate, requestBudget, onCall)
            : new MockBackend(cfg.Seed, sandbox, cfg.PCorrect, referenceSolutions: publicBank?.Entries.ToDictionary(
                entry => entry.TaskId, entry => publicBank.ReadReference(entry.TaskId), StringComparer.Ordinal));
        var liveOllama = backend as OllamaBackend;   // kept for the summary; the inert and resuming wrappers hide it
        string? version = null, digest = null;
        using var metadataTimeout = CancellationTokenSource.CreateLinkedTokenSource(ct);
        if (requestBudget is not null)
            metadataTimeout.CancelAfter(TimeSpan.FromMilliseconds(cfg.TimeoutMs ?? 120_000));
        try
        {
            if (cfg.Backend == RqcBackendKind.Ollama)
            {
                version = await OllamaBackend.VersionAsync(client!, cfg.OllamaBaseUrl, metadataTimeout.Token).ConfigureAwait(false);
                digest = await OllamaBackend.DigestAsync(client!, cfg.OllamaBaseUrl, cfg.Model!, metadataTimeout.Token).ConfigureAwait(false);
            }
        }
        catch (Exception error) when (requestBudget is not null && error is HttpRequestException or IOException or InvalidOperationException or JsonException or OperationCanceledException)
        {
            throw requestBudget.Fail("MODEL_METADATA_ERROR", "metadata", null, error.Message, error);
        }
        if (requestBudget is not null && digest != requestPolicy!.ModelManifestSha256)
            throw requestBudget.Fail("MODEL_IDENTITY_MISMATCH", "metadata", null, "The server model digest differs from the fixed policy.");
        var warmedUp = false;
        if (backend is OllamaBackend ollama && cfg.WarmUp)
        {
            await ollama.WarmUpAsync(ct).ConfigureAwait(false);
            warmedUp = true;
            log?.WriteLine("[warm-up] model loaded; first-request output discarded");
        }

        if (cfg.Inert)
        {
            backend = new InertBackend(backend);
            log?.WriteLine("[inert] negative control: the generator ignores all feedback");
        }
        ResumingBackend? resuming = null;
        List<JsonObject>? recorded = null;
        if (cfg.ResumeFrom is { } resumeFrom)
        {
            // read everything before candidates.jsonl in the output directory is reopened for writing
            recorded = ReadRecord(resumeFrom);
            // the logged self-verdicts come from the interrupted run's trials.jsonl beside its candidates.jsonl
            var logged = ReadRecord(Path.Combine(Path.GetDirectoryName(Path.GetFullPath(resumeFrom))!, "trials.jsonl")).Select(l => l["selfVerdict"]).ToList();
            if (logged.Count < recorded.Count)
            {
                // the two files of a killed run can end at different steps; only steps present in both are replayed
                log?.WriteLine($"[resume] trials.jsonl ends at step {logged.Count}, candidates.jsonl at {recorded.Count}: replaying the first {logged.Count}");
                recorded = [.. recorded.Take(logged.Count)];
            }
            var generations = recorded.Where(c => c["reused"]?.GetValue<bool>() == false).Select(c => c["generation"]!.GetValue<string>()).ToList();
            var verdicts = recorded.Select((c, i) => (c, i)).Where(x => x.c["selfRationale"] is not null)
                .Select(x => (logged[x.i]?.GetValue<string>() switch
                {
                    "pass" => true,
                    "fail" => false,
                    _ => throw new InvalidDataException("A recorded self-verifier reply needs a pass/fail verdict."),
                }, x.c["selfRationale"]!.GetValue<string>())).ToList();
            backend = resuming = new ResumingBackend(backend, generations, verdicts,
                advanceReplayBackend: (publicBank is not null || requestPolicy is not null) && cfg.Backend == RqcBackendKind.Mock);
            log?.WriteLine($"[resume] replaying {recorded.Count} steps ({generations.Count} generations, {verdicts.Count} verdicts) from {resumeFrom}");
        }

        var steps = new List<StepRecord>();
        var clock = Stopwatch.StartNew();
        await using var candidates = cfg.SaveCandidates ? new StreamWriter(Path.Combine(outDir, "candidates.jsonl"), false, new System.Text.UTF8Encoding(false)) : null;
        await using (var writer = new StreamWriter(trialsPath, false, new System.Text.UTF8Encoding(false)))
        {
            await Harness.RunAsync(new RunOptions(backend, cfg.Trials, cfg.Rounds, cfg.Seed, cfg.Tasks, sandbox, cfg.PruneThreshold, cfg.PruneMinCalls, () => 0, step =>
            {
                var trial = StepJson(step);
                stepInFlight = steps.Count + 1;
                if (publicBank is not null)
                {
                    trial["publicBankManifestSha256"] = publicBank.ManifestSha256;
                    trial["runFingerprint"] = runFingerprint;
                }
                if (requestPolicy is not null)
                {
                    trial["runFingerprint"] = runFingerprint;
                    trial["taskBankManifestSha256"] = requestPolicy.Exposure.BankManifestSha256;
                    trial["requestPolicySha256"] = requestPolicy.Sha256;
                    trial["promptExposureSha256"] = requestPolicy.Exposure.Sha256;
                    trial["verifierInstructionVersion"] = requestPolicy.Exposure.VerifierInstructionVersion;
                    trial["plannedVisibleCaseIndices"] = JsonSerializer.SerializeToNode(visibleByTask![step.TaskId]);
                }
                var line = JsFormat.Stringify(trial);
                writer.Write(line + "\n");
                if (recorded is not null && steps.Count < recorded.Count)
                {
                    // the replayed prefix must reproduce the interrupted run step for step
                    var r = recorded[steps.Count];
                    if (r["skillId"]?.GetValue<string>() != step.SkillId || r["execOk"]?.GetValue<bool>() != step.ExecOk || r["reused"]?.GetValue<bool>() != step.Reused)
                        throw new InvalidOperationException($"resume diverged at step {steps.Count}: recorded {r["skillId"]}, replayed {step.SkillId}");
                }
                var candidate = new JsonObject
                {
                    ["step"] = steps.Count,
                    ["skillId"] = step.SkillId,
                    ["reused"] = step.Reused,
                    ["execOk"] = step.ExecOk,
                    ["code"] = step.Code,
                    ["generation"] = step.Generation,
                    ["selfRationale"] = step.SelfRationale,
                };
                if (publicBank is not null)
                {
                    candidate["publicBankManifestSha256"] = publicBank.ManifestSha256;
                    candidate["runFingerprint"] = runFingerprint;
                }
                if (requestPolicy is not null)
                {
                    candidate["runFingerprint"] = runFingerprint;
                    candidate["taskBankManifestSha256"] = requestPolicy.Exposure.BankManifestSha256;
                    candidate["requestPolicySha256"] = requestPolicy.Sha256;
                    candidate["promptExposureSha256"] = requestPolicy.Exposure.Sha256;
                    candidate["verifierInstructionVersion"] = requestPolicy.Exposure.VerifierInstructionVersion;
                    candidate["plannedVisibleCaseIndices"] = JsonSerializer.SerializeToNode(visibleByTask![step.TaskId]);
                }
                if (step.SelfReply is not null)
                    candidate["selfReply"] = step.SelfReply;   // the whole verifier reply when the rationale is truncated
                candidates?.Write(candidate.ToJsonString() + "\n");
                // every step reaches the disk before the next one starts, so a killed run loses at most the step in flight
                writer.Flush();
                candidates?.Flush();
                steps.Add(StepRecord.Parse(line));
                if (requestBudget is not null)
                    requestBudget.CompletedSteps = steps.Count;
                if (steps.Count % 200 == 0)
                {
                    var secs = clock.Elapsed.TotalSeconds;
                    log?.WriteLine($"[progress] {steps.Count} steps  {JsFormat.ToFixed(secs, 0)}s  {JsFormat.ToFixed(steps.Count / secs, 2)} steps/s");
                }
            }) { TrialTasks = allocatedTasks }, ct).ConfigureAwait(false);
        }

        var analysis = RqcAnalysis.Analyze(steps, new RqcConfig(cfg.Seed, cfg.PruneThreshold, cfg.PruneMinCalls));
        var mock = cfg.Backend == RqcBackendKind.Mock;
        var summary = new JsonObject { ["mode"] = mock ? "simulation" : "live" };
        if (mock)
            summary["simulationNote"] = "Mock backend: injected hallucination=0.30, miss=0.10. These validate the estimator, not the phenomenon. Do not cite as empirical.";
        summary["config"] = cfg.ConfigJson();
        if (requestPolicy is not null)
            summary["requestPolicy"] = JsonSerializer.SerializeToNode(new
            {
                sha256 = requestPolicy.Sha256, exposureSha256 = requestPolicy.Exposure.Sha256,
                scenario = requestPolicy.Exposure.Scenario, requestsChecked = requestBudget?.RequestsChecked ?? 0,
                verifierInstructionVersion = requestPolicy.Exposure.VerifierInstructionVersion, keepAliveSeconds = requestPolicy.KeepAliveSeconds,
                taskBankManifestSha256 = requestPolicy.Exposure.BankManifestSha256,
                note = mock ? "Simulation only; no external tokenizer or model is run by this mock backend."
                    : "Each actual request was checked before dispatch; the original full oracle task was retained.",
            });
        if (publicBank is null && requestPolicy is not null && allocatedTasks is not null)
            summary["builtinBank"] = JsonSerializer.SerializeToNode(new
            {
                manifestSha256 = Bench.ManifestSha256, poolTasks = Bench.Tasks.Count,
                taskAllocation = "balanced-permutation-v1", callingConvention = "unchanged original JavaScript-literal bench",
                plannedSlotsPerConditionPerRound = (long)cfg.Trials * cfg.Tasks,
                plannedExposurePerTask = Bench.Tasks.ToDictionary(task => task.Id,
                    task => allocatedTasks.Sum(trial => trial.Count(t => t.Id == task.Id)), StringComparer.Ordinal),
            });
        if (publicBank is not null && allocatedTasks is not null)
        {
            var exposure = publicBank.Entries.ToDictionary(entry => entry.TaskId, _ => 0, StringComparer.Ordinal);
            foreach (var task in allocatedTasks.SelectMany(row => row))
                exposure[task.Id]++;
            summary["publicBank"] = new JsonObject
            {
                ["manifestSha256"] = publicBank.ManifestSha256,
                ["authorReview"] = publicBank.AuthorReview,
                ["poolTasks"] = publicBank.Entries.Count,
                ["taskAllocation"] = "balanced-permutation-v1",
                ["plannedSlotsPerConditionPerRound"] = (long)cfg.Trials * cfg.Tasks,
                ["minimumPlannedExposure"] = exposure.Values.Min(),
                ["maximumPlannedExposure"] = exposure.Values.Max(),
                ["plannedExposurePerTask"] = new JsonObject(exposure.Select(pair =>
                    new KeyValuePair<string, JsonNode?>(pair.Key, JsonValue.Create(pair.Value)))),
            };
        }
        summary["sampling"] = new JsonObject
        {
            ["mode"] = mock ? "simulation" : "live",
            ["model"] = mock ? null : cfg.Model,
            ["temperature"] = mock ? null : cfg.Temperature,
            ["seed"] = cfg.SamplingSeed,
            ["ollamaVersion"] = version,
        };
        if (!mock)
        {
            summary["sampling"]!["modelDigest"] = digest;
            if (liveOllama is not null)
            {
                summary["sampling"]!["abortedReplies"] = liveOllama.AbortedReplies;
                if (cfg.MaxReplyTokens is not null)
                    summary["sampling"]!["lengthLimitedReplies"] = liveOllama.LengthLimitedReplies;
                summary["sampling"]!["nonConformingVerdicts"] = liveOllama.NonConformingVerdicts;
                if (cfg.VerdictFallback)
                    summary["sampling"]!["fallbackVerdicts"] = liveOllama.FallbackVerdicts;
            }
            summary["sampling"]!["warmUp"] = warmedUp;
        }
        foreach (var key in new[] { "analysisUnit", "nSkills", "nExecutions" })
            summary[key] = analysis[key]?.DeepClone();
        if (cfg.TaskIdsPath is not null)
            summary["taskSelection"] = new JsonObject
            {
                ["path"] = cfg.TaskIdsPath, ["sha256"] = cfg.TaskIdsSha256,
                ["tasks"] = File.ReadAllLines(cfg.TaskIdsPath).Count(l => l.Trim().Length > 0),
                ["note"] = "stage 4 of the P2-A plan: the balanced allocation is drawn from these tasks only",
            };
        summary["fingerprint"] = cfg.Fingerprint();
        summary["gitHash"] = gitHash ?? GitHash();
        if ((string?)summary["gitHash"] == "unknown")
            log?.WriteLine("[warning] no code commit recorded: not a git checkout; set AIJADE_GIT_COMMIT to the commit this copy was made from");
        foreach (var key in new[] { "conditions", "table", "perCellCI", "diagnostics", "diffInDiff", "effectSizes", "multiplicity", "factorialInteraction", "chiSquare",
                     "chiSquareSelfVerification", "chiSquareExecutionLevel", "mcnemarEnvFeedback", "power", "powerReference" })
            summary[key] = analysis[key]?.DeepClone();
        summary["preregistrationDeviation"] = new JsonArray(Harness.ValidatePreregistration(new RunOptions(backend, cfg.Trials, cfg.Rounds, cfg.Seed, cfg.Tasks, sandbox,
            cfg.PruneThreshold, cfg.PruneMinCalls) { TrialTasks = allocatedTasks }).Select(d => (JsonNode?)d)
            .Concat(cfg.Temperature != 0 ? [(JsonNode?)$"temperature: run={JsFormat.Number(cfg.Temperature)} preregistered=0"] : [])
            .Concat(cfg.Inert ? [(JsonNode?)"negative control: inert generator (feedback never reaches generate)"] : []).ToArray());
        if (resuming is not null)
        {
            summary["resumed"] = new JsonObject
            {
                ["replayedSteps"] = recorded!.Count,
                ["replayedGenerations"] = resuming.ReplayedGenerations,
                ["replayedVerifications"] = resuming.ReplayedVerifications,
                ["note"] = publicBank is not null && mock
                    ? "recorded simulation calls were checked while advancing the seeded backend; the remaining simulation continues from the same random state"
                    : "the run was interrupted by an infrastructure timeout; the recorded generations and self-verification replies of the interrupted run were replayed (and checked step by step) before the live backend took over",
            };
            summary["preregistrationDeviation"]!.AsArray().Add($"resumed: steps 0–{recorded.Count - 1} replayed from the interrupted run after an infrastructure timeout");
        }
        summary["degeneracy"] = analysis["degeneracy"]?.DeepClone();
        summary["loopDiagnostics"] = analysis["loopDiagnostics"]?.DeepClone();
        await File.WriteAllTextAsync(Path.Combine(outDir, "summary.json"), JsFormat.Stringify(summary, 2) + "\n", ct).ConfigureAwait(false);
        if (callLog is not null)
        {
            await callLog.DisposeAsync().ConfigureAwait(false);
            summary["callsRecorded"] = callIndex;
        }
        return (outDir, summary);
    }
}
