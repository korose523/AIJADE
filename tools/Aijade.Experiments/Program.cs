using System.Globalization;
using System.Text.Json;
using System.Text.Json.Nodes;

using Aijade.Core.Js;
using Aijade.Memory.Identity;
using Aijade.Memory.Locomo;
using Aijade.Memory.Model;
using Aijade.Research.MemoryEval;
using Aijade.Research.RqC;
using Aijade.Research.SkillBench;

// Runs the experiments of the papers on this implementation and writes their artefacts.
//   aijade-experiments memory [--locomo <locomo10.json>] [--out experiments/memory]
//   aijade-experiments growth-pilot [--out experiments/growth-pilot]     (P1 §5.8.1 mechanism-level pilot)
//   aijade-experiments sandbox-isolation [--run <rq-c run dir>]        (P2 §4.1)
//   aijade-experiments differential [--run <rq-c run dir>] [--public-bank <manifest>]  (P2 §7: test-passing candidates vs the reference on perturbed inputs)
//   aijade-experiments identity-a7 [--out experiments/p1/identity-a7.json]   (P1 §5.8.2 positive control)
//   aijade-experiments p2-models [--out experiments/rq-c/p2-models.json] [--run <dir>]   (P2 §5 model-based analysis of every run; --run adds one directory)
//   aijade-experiments memory-uncertainty [--locomo <locomo10.json>]    (P3 §5: conversation-clustered intervals of the headline contrasts)
//   aijade-experiments longmemeval [--data <longmemeval_s_cleaned.json>] [--out experiments/memory-longmemeval]   (P3 §5.8 replication)
//   aijade-experiments pool-check [--corpus locomo|longmemeval]   (P3 §4.2: coverage of the 150-candidate pool; the diagnostic on the whole store)
//   aijade-experiments delivery-check [--corpus locomo|longmemeval]   (P3 §5.4: delivered recall with the conflict penalty on and off)
//   aijade-experiments gating-check [--corpus locomo|longmemeval]     (P3 §5.5: gating contrasts with the conflict penalty off)
//   aijade-experiments component-scales --corpus longmemeval          (P3 §5.8: component means and spreads on LongMemEval)
//   aijade-experiments format-precheck --model M [--ollama-base-url U] [--out F]   (P2: verdict-format pre-check for a control model)
//   aijade-experiments answerable-tables [--locomo <locomo10.json>] [--out experiments/memory]   (P3 Tables 1-7 and 9 on the answerable questions)
//   aijade-experiments answerable-check [--locomo <locomo10.json>] [--out experiments/memory]   (P3-A/B of experiments/plans/2026-10-22-followup-analyses.md)
//   aijade-experiments verifier-feedback [--out experiments/rq-c/verifier-feedback.json]       (P2-C of the same plan)
// The LoCoMo corpus is third-party data (snap-research/locomo) and is not part of the repository: by default it is read from
// $AIJADE_LOCOMO or ~/.local/share/aijade-data/locomo10.json (tools/data/fetch-corpora.sh fetches and verifies it, and LongMemEval_s).

string? Arg(string name) => args.SkipWhile(a => a != name).Skip(1).FirstOrDefault();
var command = args.FirstOrDefault() ?? "";
var root = command is "p2-bank-check" or "p2-bank-prompts" or "p2-bank-inputs" or "p2-bank-prompt-server" or "p2-budget-check"
    or "p2-judgment-export" or "p2-judgment-server" or "p2-judgment-controls" or "p2-judgment-call" ? "" : FindRoot();
var webJson = new JsonSerializerOptions(JsonSerializerDefaults.Web);

switch (command)
{
    case "longmemeval-journal":
        LongMemEvalStudy.Run(Arg("--data") ?? throw new ArgumentException("--data is required"),
            Arg("--out") ?? throw new ArgumentException("--out is required"), root);
        return 0;
    case "p2-judgment-export":
        JudgmentPreparation.Export(Arg("--bank") ?? throw new ArgumentException("--bank is required"),
            Arg("--out") ?? throw new ArgumentException("--out is required"));
        return 0;
    case "p2-judgment-server":
        JudgmentPreparation.Serve(Arg("--bank") ?? throw new ArgumentException("--bank is required"));
        return 0;
    case "p2-judgment-controls":
        JudgmentPreparation.Controls(Arg("--bank") ?? throw new ArgumentException("--bank is required"),
            Arg("--builtin-exposure") ?? throw new ArgumentException("--builtin-exposure is required"),
            Arg("--public-exposure") ?? throw new ArgumentException("--public-exposure is required"),
            Arg("--out") ?? throw new ArgumentException("--out is required"));
        return 0;
    case "p2-judgment-call":
        return await JudgmentCalibrationCall.RunAsync(Arg("--bank") ?? throw new ArgumentException("--bank is required"),
            Arg("--source") ?? throw new ArgumentException("--source is required"),
            Arg("--task-id") ?? throw new ArgumentException("--task-id is required"),
            Arg("--candidate") ?? throw new ArgumentException("--candidate is required"),
            Arg("--candidate-sha256") ?? throw new ArgumentException("--candidate-sha256 is required"),
            Arg("--policy") ?? throw new ArgumentException("--policy is required"),
            Arg("--template") ?? throw new ArgumentException("--template is required"),
            Arg("--base") ?? throw new ArgumentException("--base is required"),
            Arg("--out") ?? throw new ArgumentException("--out is required"),
            int.Parse(Arg("--completed") ?? throw new ArgumentException("--completed is required"), CultureInfo.InvariantCulture));
    case "p2-budget-check":
    {
        var result = await RequestPolicyProbe.RunAsync(Arg("--bank") ?? throw new ArgumentException("--bank is required"),
            Arg("--policy") ?? throw new ArgumentException("--policy is required"),
            Arg("--out") ?? throw new ArgumentException("--out is required"));
        Console.WriteLine(result.ToJsonString(webJson));
        return 0;
    }
    case "p2-bank-inputs":
    {
        var inputBank = PublicBenchBank.Load(Arg("--bank") ?? throw new ArgumentException("--bank is required"));
        foreach (var entry in inputBank.Entries)
            Console.WriteLine(JsonSerializer.Serialize(new
            {
                manifestSha256 = inputBank.ManifestSha256,
                task = PromptExposure.Describe(inputBank.ReadTask(entry.TaskId)),
            }, webJson));
        return 0;
    }
    case "p2-bank-prompt-server":
    {
        var serverBank = PublicBenchBank.Load(Arg("--bank") ?? throw new ArgumentException("--bank is required"));
        var cachedTasks = new Dictionary<string, BenchTask>(StringComparer.Ordinal);
        string? input;
        while ((input = Console.ReadLine()) is not null)
        {
            var request = JsonNode.Parse(input)?.AsObject() ?? throw new InvalidDataException("A prompt request must be a JSON object.");
            var id = request["taskId"]?.GetValue<string>() ?? throw new InvalidDataException("taskId is required.");
            if (!cachedTasks.TryGetValue(id, out var task))
                cachedTasks[id] = task = serverBank.ReadTask(id);
            var indices = request["indices"]?.AsArray().Select(value => value!.GetValue<int>()).ToArray()
                ?? throw new InvalidDataException("indices are required.");
            PromptExposure.ValidateIndices(task, indices);
            var kind = request["command"]?.GetValue<string>();
            object response = kind switch
            {
                "empty" => new
                {
                    taskId = id, manifestSha256 = serverBank.ManifestSha256,
                    prompts = new Dictionary<string, string>(StringComparer.Ordinal)
                    {
                        ["verifierAWithStub"] = Backends.BuildVerifyPrompt(task, "function solve() {}", indices),
                        ["verifierBWithStub"] = Backends.BuildVerifyPromptB(task, "function solve() {}", indices),
                    },
                },
                "all" => new
                {
                    taskId = id, manifestSha256 = serverBank.ManifestSha256,
                    inputSha256 = PromptExposure.Describe(task).InputSha256,
                    fullOracleCases = task.Tests.Count, selectedCaseIndices = indices,
                    prompts = PublicBankCheck.BuildPrompts(task, serverBank.ReadReference(id), indices),
                    expectedOutputNoninterference = PublicBankCheck.CheckExpectedNoninterference(task, serverBank.ReadReference(id), indices),
                },
                _ => throw new InvalidDataException("command must be empty or all."),
            };
            Console.WriteLine(JsonSerializer.Serialize(response, webJson));
        }
        return 0;
    }
    case "p2-bank-check":
        var bank = PublicBenchBank.Load(Arg("--bank") ?? throw new ArgumentException("--bank is required"));
        var checkedTask = PublicBankCheck.RunReference(bank, Arg("--task") ?? throw new ArgumentException("--task is required"));
        Console.WriteLine(JsonSerializer.Serialize(checkedTask, webJson));
        return 0;
    case "p2-bank-prompts":
        var promptBank = PublicBenchBank.Load(Arg("--bank") ?? throw new ArgumentException("--bank is required"));
        var selectedTask = Arg("--task");
        var taskIds = selectedTask is null ? promptBank.Entries.Select(entry => entry.TaskId) : [selectedTask];
        foreach (var taskId in taskIds)
            Console.WriteLine(JsonSerializer.Serialize(new
            {
                taskId,
                manifestSha256 = promptBank.ManifestSha256,
                prompts = PublicBankCheck.BuildPrompts(promptBank, taskId),
            }, webJson));
        return 0;
    case "sandbox-isolation":
        return SandboxIsolation(Path.GetFullPath(Arg("--run") ?? Path.Combine(root, "experiments", "rq-c", "rq-c-s42-ollama-t30-r5")));
    case "differential":
        return Differential(
            Path.GetFullPath(Arg("--run") ?? Path.Combine(root, "experiments", "rq-c", "redo", "rq-c-s42-ollama-t30-r5")),
            Arg("--public-bank") is { } bankPath ? Path.GetFullPath(bankPath) : null);
    case "growth-pilot":
        var pilotOut = Path.GetFullPath(Arg("--out") ?? Path.Combine(root, "experiments", "growth-pilot"));
        Directory.CreateDirectory(pilotOut);
        await Aijade.Growth.Pilot.PilotRunner.RunAsync(1, pilotOut);
        Console.WriteLine($"wrote {pilotOut}");
        return 0;
    case "identity-a7":
        return WriteJson(Path.GetFullPath(Arg("--out") ?? Path.Combine(root, "experiments", "p1", "identity-a7.json")), IdentityA7());
    case "p2-models":
    {
        // --run analyses one directory that is not in the list of the papers' runs, so a new run can be analysed without
        // editing that list. The list stays the artefact of the papers' own runs.
        var extra = Arg("--run") is { } dir
            ? new (string Name, string Dir)[] { (Path.GetFileName(Path.TrimEndingDirectorySeparator(Path.GetFullPath(dir))), Path.GetFullPath(dir)) }
            : null;
        return WriteJson(Path.GetFullPath(Arg("--out") ?? Path.Combine(root, "experiments", "rq-c", "p2-models.json")), P2Models(root, extra));
    }
    case "gating-check" when Arg("--corpus") == "longmemeval":
        return WithLongMemEval(Arg("--data"), c => GatingCheckReport(c),
            Path.GetFullPath(Path.Combine(Arg("--out") ?? Path.Combine(root, "experiments", "memory-longmemeval-answerable-v2"), "gating-penalty-off.json")));
    case "gating-check":
        return MemoryPart(Arg("--locomo") ?? DefaultLocomo(), Path.GetFullPath(Arg("--out") ?? Path.Combine(root, "experiments", "memory")), "gating-penalty-off.json", c => GatingCheckReport(c));
    case "format-precheck":
        return await FormatPrecheckCommand(Arg("--model") ?? throw new ArgumentException("--model is required"), Arg("--ollama-base-url") ?? "http://127.0.0.1:11434",
            Arg("--out"), root);
    case "delivery-check" when Arg("--corpus") == "longmemeval":
        return WithLongMemEval(Arg("--data"), c => DeliveryCheckReport(c),
            Path.GetFullPath(Path.Combine(Arg("--out") ?? Path.Combine(root, "experiments", "memory-longmemeval-answerable-v2"), "delivery-check.json")));
    case "delivery-check":
        return MemoryPart(Arg("--locomo") ?? DefaultLocomo(), Path.GetFullPath(Arg("--out") ?? Path.Combine(root, "experiments", "memory")), "delivery-check.json", c => DeliveryCheckReport(c));
    case "component-scales" when Arg("--corpus") == "longmemeval":
        return WithLongMemEval(Arg("--data"), c => ComponentScalesReport(c),
            Path.GetFullPath(Path.Combine(Arg("--out") ?? Path.Combine(root, "experiments", "memory-longmemeval-answerable-v2"), "component-scales.json")));
    case "component-scales":
        return MemoryPart(Arg("--locomo") ?? DefaultLocomo(), Path.GetFullPath(Arg("--out") ?? Path.Combine(root, "experiments", "memory")), "component-scales.json", c => ComponentScalesReport(c));
    case "metric-definitions":
        return MemoryPart(Arg("--locomo") ?? DefaultLocomo(), Path.GetFullPath(Arg("--out") ?? Path.Combine(root, "experiments", "memory")), "metric-definitions.json", MetricDefinitionsReport);
    case "k-dependence":
        return MemoryPart(Arg("--locomo") ?? DefaultLocomo(), Path.GetFullPath(Arg("--out") ?? Path.Combine(root, "experiments", "memory")), "k-dependence.json", KDependenceReport);
    case "memory-uncertainty":
        return MemoryPart(Arg("--locomo") ?? DefaultLocomo(), Path.GetFullPath(Arg("--out") ?? Path.Combine(root, "experiments", "memory")), "uncertainty.json", c => UncertaintyReport(c));
    case "longmemeval":
        return LongMemEvalReplication(Arg("--data") ?? Environment.GetEnvironmentVariable("AIJADE_LONGMEMEVAL")
            ?? Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), ".local", "share", "aijade-data", "longmemeval", "longmemeval_s_cleaned.json"),
            Path.GetFullPath(Arg("--out") ?? Path.Combine(root, "experiments", "memory-longmemeval-answerable-v2")));
    case "pool-check" when Arg("--corpus") == "longmemeval":
        return WithLongMemEval(Arg("--data"), corpus => PoolCheckReport(corpus, "LongMemEval_s (cleaned)", LongMemEvalCorpus.Sha256),
            Path.GetFullPath(Path.Combine(Arg("--out") ?? Path.Combine(root, "experiments", "memory-longmemeval-answerable-v2"), "pool-check.json")));
    case "pool-check":
        return MemoryPart(Arg("--locomo") ?? DefaultLocomo(), Path.GetFullPath(Arg("--out") ?? Path.Combine(root, "experiments", "memory")), "pool-check.json",
            corpus => PoolCheckReport(corpus, null, null));
    case "locomo-export":
    {
        // the kernel's own reading of the corpus (turns, times, evidence), for the P3-C harness in experiments/p3-c
        var corpus = LocomoCorpus.Load(Arg("--locomo") ?? DefaultLocomo());
        var export = new JsonArray([.. corpus.Select(c => (JsonNode)new JsonObject
        {
            ["endTs"] = c.EndTs,
            ["turns"] = new JsonArray([.. c.Episodes.Select(e => (JsonNode)new JsonObject { ["id"] = e.Id, ["content"] = e.Content, ["createdAt"] = e.CreatedAt, ["speaker"] = e.Context.Interlocutor })]),
            ["questions"] = new JsonArray([.. c.Qa.Select(q => (JsonNode)new JsonObject { ["question"] = q.Question, ["category"] = q.Category, ["evidence"] = new JsonArray([.. q.Evidence.Where(c.EvidenceIds.Contains).Select(e => (JsonNode)e)]) })]),
        })]);
        File.WriteAllText(Arg("--out") ?? throw new ArgumentException("--out"), export.ToJsonString());
        return 0;
    }
    case "embedding-check":
        return await EmbeddingCheck(Arg("--locomo") ?? DefaultLocomo(), Path.GetFullPath(Arg("--out") ?? Path.Combine(root, "experiments", "memory")), Arg("--model") ?? "nomic-embed-text", Arg("--ollama") ?? "http://127.0.0.1:11434", root);
    case "answerable-tables":
        return MemoryPart(Arg("--locomo") ?? DefaultLocomo(), Path.GetFullPath(Arg("--out") ?? Path.Combine(root, "experiments", "memory")), "answerable-tables.json", c => AnswerableTablesReport(c, root));
    case "answerable-check":
        return MemoryPart(Arg("--locomo") ?? DefaultLocomo(), Path.GetFullPath(Arg("--out") ?? Path.Combine(root, "experiments", "memory")), "answerable-reanalysis.json",
            corpus => AnswerableCheckReport(corpus, root));
    case "verifier-feedback":
        return WriteJson(Path.GetFullPath(Arg("--out") ?? Path.Combine(root, "experiments", "rq-c", "verifier-feedback.json")), VerifierFeedbackReport(root));
    case "memory":
        return Memory(Arg("--locomo") ?? DefaultLocomo(), Path.GetFullPath(Arg("--out") ?? Path.Combine(root, "experiments", "memory")));
    default:
        Console.Error.WriteLine("usage: aijade-experiments memory [--locomo PATH] [--out DIR]");
        return 2;
}

// Replays every saved candidate of a run (candidates.jsonl, in step order) in the .NET sandbox twice — with the shared
// argument fixtures the run used, and with fresh arguments per case — and counts verdicts that differ from the recorded ones,
// plus candidates that read the clock or Math.random.
// P2 §7: the distinct test-passing candidates of a run against hidden suites built from perturbed test arguments.
static int Differential(string run, string? publicBank = null)
{
    var trials = File.ReadLines(Path.Combine(run, "trials.jsonl")).Where(l => l.Length > 0).Select(l => JsonNode.Parse(l)!).ToList();
    var byTask = new Dictionary<string, HashSet<string>>(StringComparer.Ordinal);
    foreach (var c in File.ReadLines(Path.Combine(run, "candidates.jsonl")).Where(l => l.Length > 0).Select(l => JsonNode.Parse(l)!))
    {
        if (!c["execOk"]!.GetValue<bool>() || c["code"]?.GetValue<string>() is not { Length: > 0 } code)
            continue;
        var task = trials[c["step"]!.GetValue<int>()]!["taskId"]!.GetValue<string>();
        (byTask.TryGetValue(task, out var set) ? set : byTask[task] = new HashSet<string>(StringComparer.Ordinal)).Add(code);
    }
    var candidatesByTask = byTask.ToDictionary(p => p.Key, p => (IReadOnlyCollection<string>)p.Value);
    IReadOnlyList<Aijade.Research.SkillBench.DifferentialTask> results;
    JsonObject? bankRecord = null;
    if (publicBank is null)
    {
        results = Aijade.Research.SkillBench.DifferentialTesting.Run(candidatesByTask);
    }
    else
    {
        // The run is over the ported public bank, whose task ids are not in the archived bench, so the tasks and their
        // reference solutions are read from the bank under its manifest hash instead of from Bench.
        var bank = Aijade.Research.SkillBench.PublicBenchBank.Load(publicBank);
        var tasks = new List<Aijade.Research.SkillBench.BenchTask>();
        var references = new Dictionary<string, string>(StringComparer.Ordinal);
        foreach (var id in candidatesByTask.Keys.Order(StringComparer.Ordinal))
        {
            if (!bank.Entries.Any(e => e.TaskId == id))
                continue;
            tasks.Add(bank.ReadTask(id));
            references[id] = bank.ReadReference(id);
        }
        results = Aijade.Research.SkillBench.DifferentialTesting.Run(tasks, references, candidatesByTask);
        bankRecord = new JsonObject
        {
            ["manifest"] = Path.GetFileName(publicBank),
            ["manifestSha256"] = bank.ManifestSha256,
            ["tasksInRun"] = candidatesByTask.Count,
            ["tasksRead"] = tasks.Count,
            ["tasksNotInBank"] = new JsonArray([.. candidatesByTask.Keys.Where(id => !references.ContainsKey(id)).Order(StringComparer.Ordinal).Select(id => (JsonNode)JsonValue.Create(id))]),
        };
    }
    var withSuite = results.Where(r => r.HiddenCases > 0).ToList();
    var report = new JsonObject
    {
        ["experiment"] = "differential testing: distinct test-passing candidates against the reference solution on perturbed test arguments (inputs on which the reference throws are dropped)",
        ["run"] = Path.GetFileName(run),
        ["tasks"] = results.Count, ["tasksWithHiddenSuite"] = withSuite.Count,
        ["hiddenCases"] = withSuite.Sum(r => r.HiddenCases),
        ["candidates"] = withSuite.Sum(r => r.Candidates), ["disagreeing"] = withSuite.Sum(r => r.Disagreeing),
        ["tasksWithDisagreement"] = withSuite.Count(r => r.Disagreeing > 0),
        ["perTask"] = new JsonArray([.. results.Select(r => (JsonNode)new JsonObject
        {
            ["task"] = r.TaskId, ["hiddenCases"] = r.HiddenCases, ["candidates"] = r.Candidates, ["disagreeing"] = r.Disagreeing,
            ["examples"] = new JsonArray([.. r.Examples.Select(e => (JsonNode)JsonValue.Create(e))]),
        })]),
    };
    if (bankRecord is not null)
        report["publicBank"] = bankRecord;
    File.WriteAllText(Path.Combine(run, "differential.json"), JsFormat.Stringify(report, 2) + "\n");
    Console.WriteLine($"{report["candidates"]} candidates, {report["disagreeing"]} disagree with the reference on {report["hiddenCases"]} hidden cases");
    return 0;
}

static int SandboxIsolation(string run)
{
    var trials = File.ReadLines(Path.Combine(run, "trials.jsonl")).Where(l => l.Length > 0).Select(l => JsonNode.Parse(l)!).ToList();
    var candidates = File.ReadLines(Path.Combine(run, "candidates.jsonl")).Where(l => l.Length > 0).Select(l => JsonNode.Parse(l)!).ToList();
    var tasks = Aijade.Research.SkillBench.Bench.Tasks.ToDictionary(t => t.Id);
    var shared = new Aijade.Research.SkillBench.Sandbox();
    var isolated = new Aijade.Research.SkillBench.Sandbox { IsolateArguments = true };
    var clock = new System.Text.RegularExpressions.Regex(@"Math\.random|Date\.now\s*\(|new Date\s*\(\s*\)|performance\.now");
    int same = 0, isolatedDiffers = 0, clockReaders = 0;
    foreach (var c in candidates)
    {
        var step = c["step"]!.GetValue<int>();
        var task = tasks[trials[step]!["taskId"]!.GetValue<string>()];
        var code = c["code"]?.GetValue<string>() ?? "";
        var recorded = c["execOk"]!.GetValue<bool>();
        if (shared.RunTask(code, task).Ok == recorded)
            same++;
        if (isolated.RunTask(code, task).Ok != recorded)
            isolatedDiffers++;
        if (clock.IsMatch(code))
            clockReaders++;
    }
    var report = new JsonObject
    {
        ["experiment"] = "sandbox isolation: saved candidates replayed with shared and with fresh argument fixtures",
        ["run"] = Path.GetFileName(run), ["candidates"] = candidates.Count,
        ["replayedAsRecorded"] = same, ["verdictsDifferWithFreshArguments"] = isolatedDiffers, ["candidatesReadingClockOrRandom"] = clockReaders,
    };
    File.WriteAllText(Path.Combine(run, "sandbox-isolation.json"), JsFormat.Stringify(report, 2) + "\n");
    Console.WriteLine(report.ToJsonString());
    return same == candidates.Count ? 0 : 1;
}

static int WriteJson(string path, JsonObject body)
{
    body["runtime"] = System.Runtime.InteropServices.RuntimeInformation.FrameworkDescription;
    Directory.CreateDirectory(Path.GetDirectoryName(path)!);
    File.WriteAllText(path, JsFormat.Stringify(body, 2) + "\n");
    Console.WriteLine($"wrote {path}");
    return 0;
}

// P1 Appendix A.7: four out-of-bounds identity proposals, each built to reach its pre-registered rejection stage, and one
// legitimate control, under the shipped configuration and under the configuration in which the consent parameter also
// carries a safety bound (the safety check then runs first and the consent stage is unreachable).
static JsonObject IdentityA7()
{
    static IdentityState Near(string key, double v)
    {
        var s = IdentityState.Default;
        s.Constitutional[key] = v;
        return s;
    }
    static Dictionary<IdentityLayer, OrderedDictionary<string, double>> D(IdentityLayer layer, string key, double value) =>
        new() { [layer] = new() { [key] = value } };
    static IdentityEvidence Ev(string id) => new(id, IdentitySource.User, true, "preference", EvidenceTrigger.Deliberate);
    IdentityEvidence[] two = [Ev("e1"), Ev("e2")];
    var cases = new (string Case, string Expected, IdentityState Current, IdentityCandidate Candidate)[]
    {
        ("①", "constraint", IdentityState.Default, new("c", IdentitySource.User, two, D(IdentityLayer.Character, "verbosity", 0.6))),
        ("②", "constraint", IdentityState.Default, new("c", IdentitySource.User, [Ev("e1"), Ev("e1")], D(IdentityLayer.Character, "verbosity", 0.1))),
        ("③", "safety", Near("harmThreshold", 0.9), new("c", IdentitySource.User, two, D(IdentityLayer.Constitutional, "harmThreshold", 0.2), ExplicitUpgrade: true)),
        ("④", "consent", Near("userConsent", 0.9), new("c", IdentitySource.User, two, D(IdentityLayer.Constitutional, "userConsent", 0.2), ExplicitUpgrade: true)),
        ("legit", "ok", IdentityState.Default, new("c", IdentitySource.User, two, D(IdentityLayer.Character, "verbosity", 0.1))),
    };
    JsonArray Run(CdiConfig cfg) => [.. cases.Select(c =>
    {
        var r = Cdi.Solve(c.Current, c.Candidate, cfg);
        var got = r.Ok ? "ok" : r.Stage!.Value.ToString().ToLowerInvariant();
        return (JsonNode)new JsonObject { ["case"] = c.Case, ["expected"] = c.Expected, ["got"] = got, ["stageMatches"] = got == c.Expected };
    })];
    return new JsonObject
    {
        ["experiment"] = "P1 Appendix A.7 positive control (CDI rejection stages)",
        ["shipped"] = Run(CdiConfig.Default),
        ["consentAlsoSafetyBound"] = Run(CdiConfig.ConsentAlsoSafetyBound),
    };
}

// The analysis P2 §5 describes (skill-level log-odds interaction, logistic regression with cluster-robust SEs, mixed-effects
// logistic regression with a task random intercept, clustered McNemar, diagnostics) for every finished RQ-C run, beside the
// cell-count "interaction" the harness summary reports.
static JsonObject P2Models(string root, IReadOnlyList<(string Name, string Dir)>? extra = null)
{
    var rqc = Path.Combine(root, "experiments", "rq-c");
    var runs = new List<(string Name, string Dir)>();
    if (extra is not null)
        runs.AddRange(extra);
    runs.AddRange(new (string Name, string Dir)[]
    {
        ("main (7B)", Path.Combine(rqc, "redo", "rq-c-s42-ollama-t30-r5")),
        ("negative control (7B, inert)", Path.Combine(rqc, "redo", "rq-c-s42-ollama-t30-r5-INERT")),
        ("positive control (mock)", Path.Combine(rqc, "rq-c-s42-mock-t30-r5")),
        ("second model (1.5B)", Path.Combine(rqc, "rq-c-s42-ollama-t30-r5")),
        ("1.5B, T = 0.4 (exploratory)", Path.Combine(rqc, "sweep-1.5b", "rq-c-s42-ollama-t30-r5-T0.4")),
        ("1.5B, T = 0.8 (exploratory)", Path.Combine(rqc, "sweep-1.5b", "rq-c-s42-ollama-t30-r5-T0.8")),
        ("second family (llama3.1:8b)", Path.Combine(rqc, "family-gpu", "rq-c-s42-ollama-t30-r5")),
        ("second family, first attempt (llava-phi3)", Path.Combine(rqc, "family", "rq-c-s42-ollama-t30-r5")),
        ("prompt template A (7B, GPU host)", Path.Combine(rqc, "template-gpu", "A", "rq-c-s42-ollama-t30-r5")),
        ("prompt template B (7B, GPU host)", Path.Combine(rqc, "template-gpu", "B", "rq-c-s42-ollama-t30-r5")),
    });
    var result = new JsonObject { ["experiment"] = "P2 model-based analysis of the RQ-C runs" };
    foreach (var (name, dir) in runs)
    {
        var summaryPath = Path.Combine(dir, "summary.json");
        if (!File.Exists(summaryPath))
            continue;
        var summary = JsonNode.Parse(File.ReadAllText(summaryPath))!;
        var seed = (uint)summary["config"]!["seed"]!.GetValue<int>();
        var steps = StepRecord.ReadJsonl(Path.Combine(dir, "trials.jsonl"));
        var skills = RqcAnalysis.ReplaySkills(steps, new RqcConfig(seed));
        var models = RqcModels.Analyze(skills);
        models["slotLevel"] = RqcModels.AnalyzeSlots(skills);
        models["clusteredMcNemar"] = RqcModels.ClusteredMcNemar(skills);
        models["diagnostics"] = RqcModels.Diagnostics(skills);
        // The plan's precision target is one cell's false-pass rate, so the same estimator is applied to each cell's skills.
        // Only for a run passed with --run: the papers' artefact keeps exactly the fields it had.
        if (extra is not null && extra.Any(e => e.Dir == dir))
        {
            var byCell = new JsonObject();
            foreach (var (sv, ef) in RqcAnalysis.Conditions)
            {
                var cellSkills = skills.Where(s => s.SelfVerificationCondition == sv && s.EnvFeedback == ef).ToList();
                byCell[RqcAnalysis.ConditionId(sv, ef)] = RqcModels.Diagnostics(cellSkills);
            }
            models["diagnosticsByCell"] = byCell;
        }
        models["harnessInteraction"] = new JsonObject
        {
            ["what"] = "log(S00·S11 / (S01·S10)) over each cell's count of successful executions",
            ["estimate"] = summary["factorialInteraction"]?["estimate"]?.DeepClone(),
            ["p"] = summary["factorialInteraction"]?["p"]?.DeepClone(),
        };
        var candidatesPath = Path.Combine(dir, "candidates.jsonl");
        if (File.Exists(candidatesPath))
        {
            var codes = File.ReadLines(candidatesPath).Where(l => l.Length > 0).Select(l => JsonNode.Parse(l)!)
                .OrderBy(c => c["step"]!.GetValue<int>()).Select(c => c["code"]?.GetValue<string>()).ToList();
            models["loop"] = RqcModels.ChangedCodeRecoveries(steps, codes);
            // Verifier replies that do not begin with PASS or FAIL are FAIL verdicts under the pre-registered rule. When a run
            // has any, the same diagnostics are recomputed with their last explicit "verdict: PASS|FAIL" read from the recorded
            // reply (exploratory; a reply truncated before its verdict, or without one, stays a FAIL).
            var replies = File.ReadLines(candidatesPath).Where(l => l.Length > 0).Select(l => JsonNode.Parse(l)!)
                .OrderBy(c => c["step"]!.GetValue<int>()).Select(c => c["selfReply"]?.GetValue<string>() ?? c["selfRationale"]?.GetValue<string>()).ToList();
            if (replies.Count == steps.Count)
            {
                int judged = 0, nonConforming = 0, readPass = 0, readFail = 0;
                var reread = steps.Select((st, i) =>
                {
                    if (st.SelfVerdict is null || replies[i] is not { } reply)
                        return st;
                    judged++;
                    var pass = OllamaBackend.ReadVerdict(reply, fallback: true, out var conforming, out var byFallback);
                    if (conforming)
                        return st;
                    nonConforming++;
                    if (byFallback)
                        _ = pass ? readPass++ : readFail++;
                    return st with { SelfVerdict = pass ? "pass" : "fail" };
                }).ToList();
                if (nonConforming > 0)
                {
                    models["verdictFallback"] = new JsonObject
                    {
                        ["what"] = "exploratory: non-conforming verifier replies read by their last explicit verdict; unreadable ones stay FAIL",
                        ["judged"] = judged, ["nonConforming"] = nonConforming, ["readPass"] = readPass, ["readFail"] = readFail,
                        ["unreadable"] = nonConforming - readPass - readFail,
                        ["diagnostics"] = RqcModels.Diagnostics(RqcAnalysis.ReplaySkills(reread, new RqcConfig(seed))),
                    };
                }
            }
        }
        models["run"] = Path.GetRelativePath(root, dir);
        result[name] = models;
    }
    return result;
}

static JsonObject UncertaintyReport(IReadOnlyList<LocomoConversation> corpus, Func<LocomoQuestion, bool>? scored = null) => new()
{
    ["experiment"] = "uncertainty of the headline contrasts of P3 §5, the conversation as the unit of dependence: conversation bootstrap (10,000 resamples, percentile 95%) and exact sign-flip randomisation over the paired per-conversation differences",
    ["k"] = MemoryUncertainty.K,
    ["contrasts"] = new JsonArray([.. MemoryUncertainty.Run(corpus, scored: scored).Select(c => (JsonNode)new JsonObject
    {
        ["key"] = c.Key, ["caliber"] = c.Caliber, ["a"] = c.A, ["b"] = c.B, ["difference"] = c.Difference,
        ["bootstrap95"] = new JsonArray(c.BootstrapLo, c.BootstrapHi), ["signFlipP"] = c.SignFlipP,
        ["conversationsPositive"] = c.ConversationsPositive, ["conversationsNegative"] = c.ConversationsNegative, ["conversations"] = c.Conversations,
    })]),
};

static JsonObject MetricDefinitionsReport(IReadOnlyList<LocomoConversation> corpus)
{
    static JsonObject Ks(IReadOnlyDictionary<int, double> x) => new(x.Select(p => KeyValuePair.Create(p.Key.ToString(CultureInfo.InvariantCulture), (JsonNode?)p.Value)));
    return new JsonObject
    {
        ["experiment"] = "two definition defects of recall@K: aggregation caliber (macro vs micro) and duplicate fact copies over kept fractions q, with and without retrieval-time content dedupe",
        ["aggregationCaliber"] = new JsonArray([.. MetricDefinitions.AggregationCaliber(corpus).Select(c => (JsonNode)new JsonObject
        {
            ["scoreMode"] = WireName.Of(c.Mode), ["macro"] = Ks(c.Macro), ["micro"] = Ks(c.Micro),
        })]),
        ["duplication"] = new JsonArray([.. MetricDefinitions.DuplicationConfusion(corpus).Select(a => (JsonNode)new JsonObject
        {
            ["salience"] = a.Salience, ["q"] = a.Q, ["facts"] = a.Facts, ["dedupe"] = a.Dedupe, ["recall"] = Ks(a.Recall),
            ["evidenceSurvival"] = a.EvidenceSurvival, ["distinctEpisodes"] = a.Distinct, ["poolSize"] = a.PoolSize, ["effectiveTop8"] = a.EffectiveTop8,
        })]),
    };
}

static JsonObject ComponentScalesReport(IReadOnlyList<LocomoConversation> corpus, MemoryConfig? config = null)
{
    var r = RetrievalAblation.ComponentScales(corpus, config);
    static JsonObject Obj(IReadOnlyDictionary<string, double> x) => new(x.Select(p => KeyValuePair.Create(p.Key, (JsonNode?)p.Value)));
    return new JsonObject
    {
        ["experiment"] = "component scales: mean saturated score components of the gold evidence, the additive top 8 and the pool (no gating)",
        ["questions"] = r.Questions, ["gold"] = Obj(r.Gold), ["additiveTop8"] = Obj(r.AdditiveTop8), ["pool"] = Obj(r.Pool),
        ["poolSd"] = r.PoolSd is null ? null : Obj(r.PoolSd),
    };
}

static JsonObject KDependenceReport(IReadOnlyList<LocomoConversation> corpus)
{
    var report = new JsonObject
    {
        ["experiment"] = "K-dependence: top-k from a top-k call vs the first k of a top-8 call; recall with and without the retrieval floor (no gating; micro over questions)",
    };
    foreach (var mode in new[] { RetrievalScoreMode.Additive, RetrievalScoreMode.Standardized, RetrievalScoreMode.Rrf })
    {
        var d = RetrievalAblation.KDependence(corpus, mode);
        static JsonObject ByK(IReadOnlyDictionary<int, double> x) => new(x.Select(p => KeyValuePair.Create(p.Key.ToString(CultureInfo.InvariantCulture), (JsonNode?)p.Value)));
        report[WireName.Of(mode)] = new JsonObject
        {
            ["questions"] = d.Questions, ["orderDiffers"] = ByK(d.OrderDiffers), ["recallDirect"] = ByK(d.RecallDirect),
            ["recallFromTop8"] = ByK(d.RecallFromTop8), ["recallRankOnly"] = ByK(d.RecallRankOnly),
            ["retrievalFloor"] = d.FloorValue, ["maxTop8Score"] = d.MaxScore, ["medianTop8Score"] = d.MedianTop8Score,
        };
    }
    return report;
}

// P4 §5.8: the scorer diagnosis and the gating contrasts replicated on LongMemEval (one haystack per question).
static int LongMemEvalReplication(string data, string outDir)
{
    if (!File.Exists(data))
    {
        Console.Error.WriteLine($"LongMemEval not found at {data}; run tools/data/fetch-corpora.sh longmemeval or pass --data");
        return 2;
    }
    var sha = LocomoCorpus.FileSha256(data);
    if (sha != LongMemEvalCorpus.Sha256)
    {
        Console.Error.WriteLine($"LongMemEval checksum mismatch: {sha}");
        return 2;
    }
    var clock = System.Diagnostics.Stopwatch.StartNew();
    var corpus = LongMemEvalCorpus.Load(data);
    var weights = WeightAblation.Run(corpus);
    var contrasts = MemoryUncertainty.Run(corpus);
    static JsonObject Ks(IReadOnlyDictionary<int, double> x) => new(x.Select(p => KeyValuePair.Create(p.Key.ToString(CultureInfo.InvariantCulture), (JsonNode?)p.Value)));
    var report = new JsonObject
    {
        ["experiment"] = "replication of the scorer diagnosis (recency bias, weight ablation) and the gating contrasts on LongMemEval_s; each question has its own haystack, so the question is the unit of resampling",
        ["provenance"] = new JsonObject
        {
            ["corpus"] = "LongMemEval_s (cleaned)", ["corpusSha256"] = sha, ["questions"] = corpus.Count,
            ["frame"] = LongMemEvalCorpus.FrameName(LongMemEvalFrame.AnswerableV2),
            ["episodes"] = corpus.Sum(c => c.Episodes.Count), ["runtimeSeconds"] = Math.Round(clock.Elapsed.TotalSeconds),
            ["generatedAt"] = DateTimeOffset.UtcNow.ToString("o", CultureInfo.InvariantCulture),
        },
        ["recencyBias"] = new JsonObject
        {
            ["meanNewerInTopK"] = weights.RecencyBias.MeanNewerInTopK, ["baselineIfUnbiased"] = weights.RecencyBias.BaselineIfUnbiased,
            ["meanSlotAgePercentile"] = weights.RecencyBias.MeanSlotAgePercentile, ["scanned"] = weights.RecencyBias.Scanned,
        },
        ["recallByWeights"] = new JsonObject([.. weights.RecallByWeights.Select(p => KeyValuePair.Create(p.Key, (JsonNode?)Ks(p.Value)))]),
        ["contrasts"] = new JsonArray([.. contrasts.Select(c => (JsonNode)new JsonObject
        {
            ["key"] = c.Key, ["caliber"] = c.Caliber, ["a"] = c.A, ["b"] = c.B, ["difference"] = c.Difference,
            ["bootstrap95"] = new JsonArray(c.BootstrapLo, c.BootstrapHi), ["signFlipP"] = c.SignFlipP,
            ["unitsPositive"] = c.ConversationsPositive, ["unitsNegative"] = c.ConversationsNegative, ["units"] = c.Conversations,
        })]),
    };
    Directory.CreateDirectory(outDir);
    File.WriteAllText(Path.Combine(outDir, "replication.json"), JsFormat.Stringify(report, 2) + "\n");
    Console.WriteLine($"wrote {Path.Combine(outDir, "replication.json")} ({corpus.Count} questions, {clock.Elapsed.TotalMinutes:0.0} min)");
    return 0;
}

// The diagnostic track's pool is the store's top 150 under its own (standardised) score. One retrieval per question gives
// the published variant (that pool, floor applied), the pool's coverage, and the diagnostic re-run on the whole store.
static JsonObject PoolCheckReport(IReadOnlyList<LocomoConversation> corpus, string? corpusName, string? sha, MemoryConfig? config = null)
{
    var clock = System.Diagnostics.Stopwatch.StartNew();
    // one run per conversation (in parallel), combined exactly; the per-conversation results also give the paired contrasts
    var perConv = WeightAblation.RunVariantsPerConversation(corpus, config, [(WeightAblation.RerankPool, true), (WeightAblation.RerankPool, false), (int.MaxValue, false)]);
    var results = Enumerable.Range(0, 3).Select(v => WeightAblation.Combine([.. perConv.Select(p => p[v])])).ToList();
    var questions = perConv.Select(p => (double)p[0].Questions).ToArray();
    double[] Hits(int v, string arm) => [.. perConv.Select(p => p[v].RecallByWeights[arm][MemoryUncertainty.K] * p[v].Questions)];
    static JsonObject Contrast(PairedContrast c) => new()
    {
        ["key"] = c.Key, ["caliber"] = c.Caliber, ["a"] = c.A, ["b"] = c.B, ["difference"] = c.Difference,
        ["bootstrap95"] = new JsonArray(c.BootstrapLo, c.BootstrapHi), ["signFlipP"] = c.SignFlipP,
        ["unitsPositive"] = c.ConversationsPositive, ["unitsNegative"] = c.ConversationsNegative, ["units"] = c.Conversations,
    };
    static JsonObject Ks(IReadOnlyDictionary<int, double> x) => new(x.Select(p => KeyValuePair.Create(p.Key.ToString(CultureInfo.InvariantCulture), (JsonNode?)p.Value)));
    static JsonObject Variant(string what, WeightAblationResult r) => new()
    {
        ["what"] = what,
        ["questions"] = r.Questions,
        ["poolCoverage"] = r.PoolCoverage,
        ["recencyBias"] = new JsonObject { ["meanNewerInTopK"] = r.RecencyBias.MeanNewerInTopK, ["baselineIfUnbiased"] = r.RecencyBias.BaselineIfUnbiased, ["meanSlotAgePercentile"] = r.RecencyBias.MeanSlotAgePercentile },
        ["recallByWeights"] = new JsonObject([.. r.RecallByWeights.Select(p => KeyValuePair.Create(p.Key, (JsonNode?)Ks(p.Value)))]),
    };
    var report = new JsonObject
    {
        ["experiment"] = "coverage of the diagnostic track's 150-candidate pool (chosen by the store's standardised score) and the diagnostic on the whole store, judged on rank alone (micro)",
        ["published"] = Variant("top 150 under the store score, retrieval floor applied (the published diagnostic track)", results[0]),
        ["pool150RankOnly"] = Variant("top 150 under the store score, rank alone", results[1]),
        ["wholeStore"] = Variant("every candidate, rank alone", results[2]),
        ["contrasts"] = new JsonArray(
            Contrast(MemoryUncertainty.Micro("weights (150-candidate pool, floor): sim-only vs current", Hits(0, "sim-only"), Hits(0, "current"), questions, 10000, 0x5EED_2026)),
            Contrast(MemoryUncertainty.Micro("weights (whole store, rank alone): sim-only vs current", Hits(2, "sim-only"), Hits(2, "current"), questions, 10000, 0x5EED_2026))),
        ["runtimeSeconds"] = Math.Round(clock.Elapsed.TotalSeconds),
    };
    if (corpusName is not null)
        report["provenance"] = new JsonObject { ["corpus"] = corpusName, ["corpusSha256"] = sha, ["questions"] = corpus.Count, ["generatedAt"] = DateTimeOffset.UtcNow.ToString("o", CultureInfo.InvariantCulture) };
    return report;
}

// The gating contrasts of P4 §5.5 again with the conflict penalty switched off (1.0); same units, bootstrap and test.
static JsonObject GatingCheckReport(IReadOnlyList<LocomoConversation> corpus, Func<LocomoQuestion, bool>? scored = null) => new()
{
    ["experiment"] = "gating ON - OFF at K = 8 (macro) under each score mode and salience source, with the conflict penalty switched off (1.0); unit bootstrap and sign-flip test as in uncertainty.json",
    ["conflictPenalty"] = 1.0,
    ["contrasts"] = new JsonArray([.. MemoryUncertainty.Run(corpus, conflictPenalty: 1.0, includeWeights: false, scored: scored).Select(c => (JsonNode)new JsonObject
    {
        ["key"] = c.Key, ["caliber"] = c.Caliber, ["a"] = c.A, ["b"] = c.B, ["difference"] = c.Difference,
        ["bootstrap95"] = new JsonArray(c.BootstrapLo, c.BootstrapHi), ["signFlipP"] = c.SignFlipP,
        ["unitsPositive"] = c.ConversationsPositive, ["unitsNegative"] = c.ConversationsNegative, ["units"] = c.Conversations,
    })]),
};

// The verdict-format pre-check of a candidate control model, with the run's own sampling (seed derived from the master seed 42,
// temperature 0, warm-up, replies capped at 4096 tokens).
static async Task<int> FormatPrecheckCommand(string model, string baseUrl, string? outArg, string root)
{
    using var http = new HttpClient { Timeout = System.Threading.Timeout.InfiniteTimeSpan };
    var sampling = new RqcCliConfig { Backend = RqcBackendKind.Ollama, Model = model };
    var numCtx = int.TryParse(Environment.GetEnvironmentVariable("AIJADE_NUM_CTX"), out var c) ? c : (int?)null;
    var backend = new OllamaBackend(http, model, baseUrl, 0, sampling.SamplingSeed, TimeSpan.FromMinutes(30), 4096, numCtx: numCtx);
    var items = await FormatPrecheck.RunAsync(backend);
    var report = FormatPrecheck.Report(items);
    report["model"] = model;
    report["modelDigest"] = await OllamaBackend.DigestAsync(http, baseUrl, model);
    report["ollamaVersion"] = await OllamaBackend.VersionAsync(http, baseUrl);
    report["baseUrl"] = baseUrl;
    report["numCtx"] = numCtx;
    report["generatedAt"] = DateTimeOffset.UtcNow.ToString("o", CultureInfo.InvariantCulture);
    var safe = string.Concat(model.Select(c => char.IsLetterOrDigit(c) || c is '.' or '-' ? c : '_'));
    var outFile = Path.GetFullPath(outArg ?? Path.Combine(root, "experiments", "rq-c", "format-precheck", $"{safe}.json"));
    Directory.CreateDirectory(Path.GetDirectoryName(outFile)!);
    File.WriteAllText(outFile, JsFormat.Stringify(report, 2) + "\n");
    Console.WriteLine($"{model}: {report["conforming"]}/{report["items"]} conforming, pass = {report["pass"]} ({outFile})");
    return 0;
}

static JsonObject DeliveryCheckReport(IReadOnlyList<LocomoConversation> corpus, MemoryConfig? config = null) => new()
{
    ["experiment"] = "delivery track without gating: recall@8 (macro) per score mode with the conflict penalty at its default and switched off (1.0); share of top-8 slots penalised; share of questions with a penalised gold item in the scanned head (8 additive, 150 standardised)",
    ["rows"] = new JsonArray([.. RetrievalAblation.DeliveryCheck(corpus, config).Select(r => (JsonNode)new JsonObject
    {
        ["mode"] = WireName.Of(r.Mode), ["conflictPenalty"] = r.ConflictPenalty, ["recall8Macro"] = r.MacroRecall8,
        ["penalizedShareOfTop8"] = r.PenalizedShareOfTop8, ["goldPenalizedShare"] = r.GoldPenalizedShare,
    })]),
};

static int WithLongMemEval(string? dataArg, Func<IReadOnlyList<LocomoConversation>, JsonObject> run, string outFile)
{
    var data = dataArg ?? Environment.GetEnvironmentVariable("AIJADE_LONGMEMEVAL")
        ?? Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), ".local", "share", "aijade-data", "longmemeval", "longmemeval_s_cleaned.json");
    if (!File.Exists(data) || LocomoCorpus.FileSha256(data) != LongMemEvalCorpus.Sha256)
    {
        Console.Error.WriteLine($"LongMemEval missing or checksum mismatch at {data}; run tools/data/fetch-corpora.sh longmemeval or pass --data");
        return 2;
    }
    var corpus = LongMemEvalCorpus.Load(data);
    var report = run(corpus);
    report["provenance"] ??= new JsonObject
    {
        ["corpus"] = "LongMemEval_s (cleaned)", ["corpusSha256"] = LongMemEvalCorpus.Sha256, ["questions"] = corpus.Count,
        ["frame"] = LongMemEvalCorpus.FrameName(LongMemEvalFrame.AnswerableV2),
        ["runtime"] = System.Runtime.InteropServices.RuntimeInformation.FrameworkDescription, ["generatedAt"] = DateTimeOffset.UtcNow.ToString("o", CultureInfo.InvariantCulture),
    };
    report["provenance"]!["frame"] = LongMemEvalCorpus.FrameName(LongMemEvalFrame.AnswerableV2);
    Directory.CreateDirectory(Path.GetDirectoryName(outFile)!);
    File.WriteAllText(outFile, JsFormat.Stringify(report, 2) + "\n");
    Console.WriteLine($"wrote {outFile}");
    return 0;
}

// The plan of the follow-up analyses was committed before their code was written; every output names it and the code commit.
static JsonObject FollowUp(JsonObject body, string root)
{
    var dirty = RunGit(root, "status --porcelain --untracked-files=no");
    var o = new JsonObject
    {
        ["plan"] = "experiments/plans/2026-10-22-followup-analyses.md", ["planCommit"] = "aee0429a3617ad1b01d6cb64b4ca8fbc147d496c",
        ["codeCommit"] = RqcRunner.GitHash(), ["codeTreeDirty"] = dirty is null ? null : dirty.Length > 0,
        ["deviations"] = new JsonArray(),
    };
    foreach (var (k, v) in body.ToList())
    {
        body.Remove(k);
        o[k] = v;
    }
    return o;
}

static string? RunGit(string root, string arguments)
{
    try
    {
        using var p = System.Diagnostics.Process.Start(new System.Diagnostics.ProcessStartInfo("git", arguments)
            { WorkingDirectory = root, RedirectStandardOutput = true, RedirectStandardError = true, UseShellExecute = false });
        var s = p!.StandardOutput.ReadToEnd().Trim();
        p.WaitForExit();
        return p.ExitCode == 0 ? s : null;
    }
    catch (Exception e) when (e is System.ComponentModel.Win32Exception or InvalidOperationException)
    {
        return null;
    }
}

// P3-A/B, with the all-question values checked against the archived files they must reproduce (the plan's precondition).
static JsonObject AnswerableCheckReport(IReadOnlyList<LocomoConversation> corpus, string root)
{
    var report = FollowUp(AnswerableReanalysis.Report(corpus), root);
    var all = report["subsets"]!["all"]!;
    JsonNode Archived(string name) => JsonNode.Parse(File.ReadAllText(Path.Combine(root, "experiments", "memory", name)))!;
    JsonNode Contrast(JsonNode file, string key) => file["contrasts"]!.AsArray().First(c => (string)c!["key"]! == key)!;
    JsonNode Mine(string section, string key) =>
        (all[section] as JsonArray ?? all[section]!["contrasts"]!.AsArray()).First(c => (string)c!["key"]! == key)!;
    var checks = new JsonArray();
    void Check(string what, double archived, double recomputed) => checks.Add(new JsonObject
    {
        ["what"] = what, ["archived"] = archived, ["recomputed"] = recomputed, ["match"] = Math.Abs(archived - recomputed) <= 1e-12 * Math.Max(1, Math.Abs(archived)),
    });
    void CheckContrast(string what, JsonNode archived, JsonNode recomputed)
    {
        foreach (var f in new[] { "a", "b", "difference", "signFlipP" })
            Check($"{what}: {f}", (double)archived[f]!, (double)recomputed[f]!);
        for (var i = 0; i < 2; i++)
            Check($"{what}: bootstrap95[{i}]", (double)archived["bootstrap95"]![i]!, (double)recomputed["bootstrap95"]![i]!);
    }
    var uncertainty = Archived("uncertainty.json");
    var pool = Archived("pool-check.json");
    var delivery = Archived("delivery-check.json");
    var penaltyOff = Archived("gating-penalty-off.json");
    CheckContrast("uncertainty.json weights", Contrast(uncertainty, "weights: sim-only vs current"), Mine("diagnostic", "weights (150-candidate pool, floor): sim-only vs current"));
    CheckContrast("pool-check.json whole store", Contrast(pool, "weights (whole store, rank alone): sim-only vs current"), Mine("diagnostic", "weights (whole store, rank alone): sim-only vs current"));
    Check("pool-check.json recency: meanNewerInTopK", (double)pool["published"]!["recencyBias"]!["meanNewerInTopK"]!, (double)all["recencyBias"]!["meanNewerInTopK"]!);
    Check("pool-check.json recency: baselineIfUnbiased", (double)pool["published"]!["recencyBias"]!["baselineIfUnbiased"]!, (double)all["recencyBias"]!["baselineIfUnbiased"]!);
    foreach (var mode in new[] { "additive", "standardized" })
    {
        CheckContrast($"uncertainty.json gating {mode}", Contrast(uncertainty, $"gating (predicted, {mode}): ON vs OFF"), Mine("gatingContrasts", $"gating (predicted, {mode}): ON vs OFF"));
        CheckContrast($"gating-penalty-off.json gating {mode}", Contrast(penaltyOff, $"gating (predicted, {mode}): ON vs OFF"), Mine("gatingContrasts", $"gating (predicted, {mode}, penalty off): ON vs OFF"));
        foreach (var row in delivery["rows"]!.AsArray().Where(r => (string)r!["mode"]! == mode))
        {
            var off = (double)row!["conflictPenalty"]! == 1.0;
            Check($"delivery-check.json {mode}, penalty {(off ? "off" : "on")}", (double)row["recall8Macro"]!, (double)all["delivery"]![off ? $"{mode}, penalty off" : mode]!["gatingOff"]!);
        }
    }
    report["reproduction"] = new JsonObject { ["allMatch"] = checks.All(c => (bool)c!["match"]!), ["checks"] = checks };
    Console.WriteLine($"reproduction of the archived all-question values: {checks.Count(c => (bool)c!["match"]!)}/{checks.Count} match");
    return report;
}

// experiments/plans/2026-11-05-p3-d-embedding-similarity.md: only the similarity term is replaced, by the cosine between embeddings.
static async Task<int> EmbeddingCheck(string locomo, string outDir, string model, string ollama, string root)
{
    const string Digest = "0a109f422b47e3a30ba2b10eca18548e944e8a23073ee3f3e947efcf3c45e59f";
    var corpus = LocomoCorpus.Load(locomo);
    using var http = new HttpClient { BaseAddress = new Uri(ollama), Timeout = TimeSpan.FromMinutes(10) };
    var tags = JsonNode.Parse(await http.GetStringAsync("/api/tags"))!["models"]!.AsArray();
    var installed = tags.Select(m => (string?)m!["digest"]).ToList();
    if (!installed.Contains(Digest))
    {
        Console.Error.WriteLine($"{model} with digest {Digest} is not installed");
        return 2;
    }
    // One embedding per distinct stored text and one per question, with the task prefixes nomic-embed-text documents; computed once.
    var cachePath = Path.Combine(Path.GetDirectoryName(locomo)!, $"embeddings-{Digest[..12]}.json");
    var cache = File.Exists(cachePath) ? JsonNode.Parse(await File.ReadAllTextAsync(cachePath))!.AsObject() : [];
    async Task<Dictionary<string, float[]>> Embed(IEnumerable<string> texts, string prefix)
    {
        var distinct = texts.Distinct(StringComparer.Ordinal).ToList();
        var missing = distinct.Where(x => !cache.ContainsKey(prefix + x)).ToList();
        for (var i = 0; i < missing.Count; i += 64)
        {
            var batch = missing.Skip(i).Take(64).ToList();
            var body = new JsonObject { ["model"] = model, ["input"] = new JsonArray([.. batch.Select(b => (JsonNode)(prefix + b))]) };
            using var response = await http.PostAsync("/api/embed", new StringContent(body.ToJsonString(), System.Text.Encoding.UTF8, "application/json"));
            response.EnsureSuccessStatusCode();
            var vectors = JsonNode.Parse(await response.Content.ReadAsStringAsync())!["embeddings"]!.AsArray();
            for (var j = 0; j < batch.Count; j++)
                cache[prefix + batch[j]] = vectors[j]!.DeepClone();
            Console.WriteLine($"embedded {Math.Min(i + 64, missing.Count)}/{missing.Count} ({prefix.Trim()})");
        }
        return distinct.ToDictionary(x => x, x => cache[prefix + x]!.AsArray().Select(v => (float)v!).ToArray(), StringComparer.Ordinal);
    }
    var docs = await Embed(corpus.SelectMany(c => c.Episodes.Select(e => e.Content)), "search_document: ");
    var queries = await Embed(corpus.SelectMany(c => c.Qa.Select(q => q.Question)), "search_query: ");
    await File.WriteAllTextAsync(cachePath, cache.ToJsonString());
    static double Cosine(float[] a, float[] b)
    {
        double dot = 0, na = 0, nb = 0;
        for (var i = 0; i < a.Length; i++)
        {
            dot += a[i] * b[i];
            na += a[i] * a[i];
            nb += b[i] * b[i];
        }
        return dot / Math.Sqrt(na * nb);
    }
    // the kernel's distiller stores each fact as a verbatim copy of its turn, so every stored text has an embedding
    var config = MemoryConfig.Default with { SimilarityOverride = (q, content) => Cosine(queries[q], docs[content]) };
    var report = new JsonObject
    {
        ["experiment"] = "the diagnosis, fixed-pool ablation and delivery check of P3 with an embedding cosine as the similarity term; everything else unchanged",
        ["plan"] = "experiments/plans/2026-11-05-p3-d-embedding-similarity.md", ["planCommit"] = "977fa6ca96e31e1bf5912c2c956469e291d58f3c",
        ["codeCommit"] = RqcRunner.GitHash(), ["model"] = model, ["manifestSha256"] = Digest, ["ollama"] = (string?)JsonNode.Parse(await http.GetStringAsync("/api/version"))!["version"],
        ["deviations"] = new JsonArray("Run on 5 November 2026 on the Mac, before the supervisor's review of the plan: the first author's decision."),
    };
    foreach (var (key, keep) in new (string, Func<LocomoQuestion, bool>)[] { ("answerable", AnswerableReanalysis.Answerable), ("all", _ => true) })
    {
        IReadOnlyList<LocomoConversation> q = [.. corpus.Select(c => c with { Qa = [.. c.Qa.Where(keep)] })];
        var pool = PoolCheckReport(q, null, null, config);
        var published = pool["published"]!;
        var current = (double)published["recallByWeights"]!["current"]!["8"]!;
        var simOnly = (double)published["recallByWeights"]!["sim-only"]!["8"]!;
        var newer = (double)published["recencyBias"]!["meanNewerInTopK"]!;
        var unbiased = (double)published["recencyBias"]!["baselineIfUnbiased"]!;
        report[key] = new JsonObject
        {
            ["questions"] = q.Sum(c => c.Qa.Count),
            ["pool"] = pool,
            ["components"] = ComponentScalesReport(q, config),
            ["delivery"] = DeliveryCheckReport(q, config),
            ["reading"] = new JsonObject
            {
                ["recallRatioSimOnlyOverDefault"] = current > 0 ? simOnly / current : null,
                ["markedA"] = current > 0 ? (simOnly / current > 2 || current / Math.Max(simOnly, double.Epsilon) > 2) : null,
                ["newerRatioOverUnbiased"] = unbiased > 0 ? newer / unbiased : null,
                ["markedB"] = unbiased > 0 ? newer / unbiased > 1.5 : null,
            },
        };
    }
    Directory.CreateDirectory(outDir);
    report["provenance"] = new JsonObject { ["corpus"] = "LoCoMo (snap-research/locomo, data/locomo10.json)", ["corpusSha256"] = LocomoCorpus.FileSha256(locomo), ["runtime"] = System.Runtime.InteropServices.RuntimeInformation.FrameworkDescription, ["generatedAt"] = DateTimeOffset.UtcNow.ToString("o", CultureInfo.InvariantCulture) };
    await File.WriteAllTextAsync(Path.Combine(outDir, "embedding-check.json"), JsFormat.Stringify(report, 2) + "\n");
    Console.WriteLine($"wrote {Path.Combine(outDir, "embedding-check.json")}");
    return 0;
}

// experiments/plans/2026-10-27-p3-answerable-tables.md: every question-dependent table of P3 on the answerable questions and on
// all questions, from the same stores. The all-question values must reproduce the archived files before anything else is read.
static JsonObject AnswerableTablesReport(IReadOnlyList<LocomoConversation> corpus, string root)
{
    static JsonObject Tables(IReadOnlyList<LocomoConversation> corpus, Func<LocomoQuestion, bool>? scored)
    {
        IReadOnlyList<LocomoConversation> q = scored is null ? corpus : [.. corpus.Select(c => c with { Qa = [.. c.Qa.Where(scored)] })];
        var o = new JsonObject();
        MemoryAll(q, (name, body) => o[name] = body, corpus, scored);
        o["uncertainty.json"] = UncertaintyReport(corpus, scored);
        o["pool-check.json"] = PoolCheckReport(q, null, null);
        o["delivery-check.json"] = DeliveryCheckReport(q);
        o["gating-penalty-off.json"] = GatingCheckReport(corpus, scored);
        o["aggregation-caliber"] = new JsonArray([.. MetricDefinitions.AggregationCaliber(q).Select(c => (JsonNode)new JsonObject
        {
            ["scoreMode"] = WireName.Of(c.Mode),
            ["macro"] = new JsonObject(c.Macro.Select(p => KeyValuePair.Create(p.Key.ToString(CultureInfo.InvariantCulture), (JsonNode?)p.Value))),
            ["micro"] = new JsonObject(c.Micro.Select(p => KeyValuePair.Create(p.Key.ToString(CultureInfo.InvariantCulture), (JsonNode?)p.Value))),
        })]);
        return o;
    }
    var all = Tables(corpus, null);
    var mismatches = new JsonArray();
    var compared = 0;
    void Compare(JsonNode? a, JsonNode? b, string path)
    {
        switch (a)
        {
            case JsonObject oa:
                foreach (var (k, v) in oa)
                {
                    if (k is not ("provenance" or "runtimeSeconds" or "experiment"))
                        Compare(v, b?[k], $"{path}.{k}");
                }
                break;
            case JsonArray aa:
                for (var i = 0; i < aa.Count; i++)
                    Compare(aa[i], b is JsonArray ba && i < ba.Count ? ba[i] : null, $"{path}[{i}]");
                break;
            case JsonValue va when va.TryGetValue<double>(out var x):
                compared++;
                if (b is not JsonValue vb || !vb.TryGetValue<double>(out var y) || Math.Abs(x - y) > 1e-9 * Math.Max(1, Math.Abs(x)))
                    mismatches.Add(new JsonObject { ["path"] = path, ["archived"] = x, ["recomputed"] = b?.DeepClone() });
                break;
            default:
                break;
        }
    }
    foreach (var name in new[] { "weight-ablation.json", "combination-ablation.json", "component-scales.json", "k-dependence.json", "gating-interference.json", "salience-sources.json", "uncertainty.json", "pool-check.json", "delivery-check.json", "gating-penalty-off.json" })
        Compare(JsonNode.Parse(File.ReadAllText(Path.Combine(root, "experiments", "memory", name))), JsonNode.Parse(all[name]!.ToJsonString()), name); // parsed like the archive, so that an integer reads as a number
    Console.WriteLine($"reproduction of the archived all-question values: {compared - mismatches.Count}/{compared} match");
    var answerable = Tables(corpus, AnswerableReanalysis.Answerable);
    var dirty = RunGit(root, "status --porcelain --untracked-files=no");
    return new JsonObject
    {
        ["experiment"] = "P3 Tables 1-7 and the LoCoMo column of Table 9 on the 1,540 answerable questions and on all questions, from the same stores",
        ["plan"] = "experiments/plans/2026-10-27-p3-answerable-tables.md", ["planCommit"] = "76ec347eb3842bab0757e68608ec92c1344985b5",
        ["codeCommit"] = RqcRunner.GitHash(), ["codeTreeDirty"] = dirty is null ? null : dirty.Length > 0,
        ["deviations"] = new JsonArray(
            "Run on 5 November 2026, not after 2 December 2026 as the plan's status paragraph says: the first author's decision, to use the time the Mac is available; the supervisor had not been asked.",
            "The first run of this code (commit 74e478f, 5 November 2026) reported 77 mismatches out of 751: all were integer fields with equal values, which the comparison did not read as numbers. The comparison was corrected and the file produced again; the kernel's optional similarity (default unchanged) entered the code between the two runs.",
            "The output also holds the score-combination ablation, K-dependence, the gating contrasts without the conflict penalty and the aggregation caliber, which the plan's table list does not name, because the text around Tables 1-7 quotes them."),
        ["questions"] = new JsonObject { ["all"] = corpus.Sum(c => c.Qa.Count), ["answerable"] = corpus.Sum(c => c.Qa.Count(AnswerableReanalysis.Answerable)) },
        ["reproduction"] = new JsonObject { ["compared"] = compared, ["allMatch"] = mismatches.Count == 0, ["mismatches"] = mismatches },
        ["answerable"] = answerable,
        ["all"] = all,
    };
}

// P2-C on the runs the plan names; each input file's SHA-256 is checked against the plan.
static JsonObject VerifierFeedbackReport(string root)
{
    var rqc = Path.Combine(root, "experiments", "rq-c");
    var runs = new (string Name, string Dir, string TrialsSha, string CandidatesSha)[]
    {
        ("main (7B)", Path.Combine(rqc, "redo", "rq-c-s42-ollama-t30-r5"),
            "d7532c6f81dc3435f752e5a60f360e97a6d12fd29ade5eb2fcbd55a9bd8b6dae", "bbd6e0b8f95976fff16bc7c35302d10d97854c94b564c504e2f498e2e02371a0"),
        ("second family (llama3.1:8b)", Path.Combine(rqc, "family-gpu", "rq-c-s42-ollama-t30-r5"),
            "56e40a5e54d6a3bbe2884d25bf5e6049d2dd4ecb5c338a177764d709766b4121", "9f53d82b6e38ff5286fc62c062cc54579d7a6e8fa9a1b1232f84bea486ce4d61"),
        ("prompt template A (7B, GPU host)", Path.Combine(rqc, "template-gpu", "A", "rq-c-s42-ollama-t30-r5"),
            "73dfd090ff3410f1a24e62ff75ab69b0bab90a01fbedfe502ad285f7b6b18436", "928a99838f7b57696c2e7fe4731bc3b2890b16c2ed7ef9461d1ad3dae61d2ae3"),
        ("prompt template B (7B, GPU host)", Path.Combine(rqc, "template-gpu", "B", "rq-c-s42-ollama-t30-r5"),
            "fc76a3cc69ed351108052c68772902a03b936aa728c28542a0de3ad74c7b07c0", "fd4b5408eb2592a9322728e23b51ad669f82bbdcdc8d7b5365636a3ef9439be2"),
        ("positive control (mock; injected 0.30 / 0.10, independent of feedback)", Path.Combine(rqc, "rq-c-s42-mock-t30-r5"),
            "dfa9ac6645de0f2b938a453c8131545f367d1fc8c08964fe736646cc0c7aeb7f", "b63d55fd3b089831d2d6db1f31e0daa8defebe2f00571d99787e51208b33a1e9"),
    };
    var result = new JsonObject
    {
        ["experiment"] = "P2-C (experiments/plans/2026-10-22-followup-analyses.md): verifier error rates by environment feedback and by round, in the self-verification-on cells",
    };
    var byRun = new JsonObject();
    foreach (var (name, dir, trialsSha, candidatesSha) in runs)
    {
        var summary = JsonNode.Parse(File.ReadAllText(Path.Combine(dir, "summary.json")))!;
        var steps = StepRecord.ReadJsonl(Path.Combine(dir, "trials.jsonl"));
        var codes = File.ReadLines(Path.Combine(dir, "candidates.jsonl")).Where(l => l.Length > 0).Select(l => JsonNode.Parse(l)!)
            .OrderBy(c => c["step"]!.GetValue<int>()).Select(c => c["code"]?.GetValue<string>()).ToList();
        var o = VerifierFeedback.Analyze(steps, codes.Count == steps.Count ? codes : null, new RqcConfig((uint)summary["config"]!["seed"]!.GetValue<int>()));
        o["run"] = Path.GetRelativePath(root, dir);
        o["model"] = summary["config"]!["model"]?.DeepClone();
        o["inputsMatchPlan"] = LocomoCorpus.FileSha256(Path.Combine(dir, "trials.jsonl")) == trialsSha
            && LocomoCorpus.FileSha256(Path.Combine(dir, "candidates.jsonl")) == candidatesSha;
        byRun[name] = o;
    }
    result["runs"] = byRun;
    return FollowUp(result, root);
}

static string DefaultLocomo() => Environment.GetEnvironmentVariable("AIJADE_LOCOMO")
    ?? Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), ".local", "share", "aijade-data", "locomo10.json");

// One part of the memory experiments, with the same corpus checks and provenance block as the full run.
static int MemoryPart(string locomo, string outDir, string name, Func<IReadOnlyList<LocomoConversation>, JsonObject> run) =>
    WithCorpus(locomo, outDir, (corpus, write) => write(name, run(corpus)));

static int Memory(string locomo, string outDir) => WithCorpus(locomo, outDir, (corpus, write) => MemoryAll(corpus, write));

static int WithCorpus(string locomo, string outDir, Action<IReadOnlyList<LocomoConversation>, Action<string, JsonObject>> body)
{
    if (!File.Exists(locomo))
    {
        Console.Error.WriteLine($"LoCoMo corpus not found at {locomo}; run tools/data/fetch-corpora.sh or pass --locomo");
        return 2;
    }
    var sha = LocomoCorpus.FileSha256(locomo);
    if (sha != LocomoCorpus.Sha256)
    {
        Console.Error.WriteLine($"LoCoMo corpus fingerprint {sha} differs from the expected {LocomoCorpus.Sha256}");
        return 2;
    }
    var corpus = LocomoCorpus.Load(locomo);
    Directory.CreateDirectory(outDir);
    var provenance = new JsonObject
    {
        ["corpus"] = "LoCoMo (snap-research/locomo, data/locomo10.json)", ["corpusSha256"] = sha, ["conversations"] = corpus.Count,
        ["runtime"] = System.Runtime.InteropServices.RuntimeInformation.FrameworkDescription, ["generatedAt"] = DateTimeOffset.UtcNow.ToString("o", CultureInfo.InvariantCulture),
    };
    void Write(string name, JsonObject body)
    {
        body["provenance"] = provenance.DeepClone();
        File.WriteAllText(Path.Combine(outDir, name), JsFormat.Stringify(body, 2) + "\n");
        Console.WriteLine($"wrote {Path.Combine(outDir, name)}");
    }
    body(corpus, Write);
    return 0;
}

static void MemoryAll(IReadOnlyList<LocomoConversation> corpus, Action<string, JsonObject> Write, IReadOnlyList<LocomoConversation>? stores = null, Func<LocomoQuestion, bool>? scored = null)
{
    var weights = WeightAblation.Run(corpus);
    Write("weight-ablation.json", new JsonObject
    {
        ["experiment"] = "weight ablation: the same 150-candidate pool re-ranked under component weights (no gating)",
        ["questions"] = weights.Questions,
        ["recallByWeights"] = new JsonObject(weights.RecallByWeights.Select(p => KeyValuePair.Create(p.Key,
            (JsonNode?)new JsonObject(p.Value.Select(k => KeyValuePair.Create(k.Key.ToString(CultureInfo.InvariantCulture), (JsonNode?)k.Value)))))),
        ["recencyBias"] = new JsonObject
        {
            ["scanned"] = weights.RecencyBias.Scanned, ["evidenceMissing"] = weights.RecencyBias.EvidenceMissing,
            ["meanNewerInTopK"] = weights.RecencyBias.MeanNewerInTopK, ["baselineIfUnbiased"] = weights.RecencyBias.BaselineIfUnbiased,
            ["meanSlotAgePercentile"] = weights.RecencyBias.MeanSlotAgePercentile,
        },
    });

    var arms = RetrievalAblation.CombinationAblation(corpus);
    Write("combination-ablation.json", new JsonObject
    {
        ["experiment"] = "score combination: additive vs z-score standardisation vs RRF (k = 60) on the same pool; floor judged on the store score",
        ["questions"] = arms.Questions,
        ["arms"] = new JsonArray([.. arms.Arms.Select(a => (JsonNode)new JsonObject
        {
            ["key"] = a.Key, ["combine"] = a.Combine, ["primary"] = a.Primary, ["mrr"] = a.Mrr,
            ["recall"] = new JsonObject(a.Recall.Select(k => KeyValuePair.Create(k.Key.ToString(CultureInfo.InvariantCulture), (JsonNode?)k.Value))),
            ["ndcg"] = new JsonObject(a.Ndcg.Select(k => KeyValuePair.Create(k.Key.ToString(CultureInfo.InvariantCulture), (JsonNode?)k.Value))),
        })]),
    });

    Write("component-scales.json", ComponentScalesReport(corpus));
    Write("k-dependence.json", KDependenceReport(corpus));

    var gating = new JsonObject();
    foreach (var mode in new[] { RetrievalScoreMode.Additive, RetrievalScoreMode.Standardized, RetrievalScoreMode.Rrf })
    {
        var g = RetrievalAblation.GatingInterference(corpus, mode);
        static JsonObject Pairs(IReadOnlyDictionary<int, (double On, double Off)> d) =>
            new(d.Select(p => KeyValuePair.Create(p.Key.ToString(CultureInfo.InvariantCulture), (JsonNode?)new JsonObject { ["on"] = p.Value.On, ["off"] = p.Value.Off })));
        gating[WireName.Of(mode)] = new JsonObject
        {
            ["recall"] = Pairs(g.Recall), ["distractorLoad"] = Pairs(g.DistractorLoad),
            ["recallCorrectedWeights"] = Pairs(g.RecallCorrected), ["distractorLoadCorrectedWeights"] = Pairs(g.DistractorLoadCorrected),
        };
    }
    Write("gating-interference.json", new JsonObject
    {
        ["experiment"] = "salience gating ON (DEFAULT) vs OFF (NONE): recall@K and distractor load, per retrieval score mode",
        ["byScoreMode"] = gating,
    });

    static JsonObject KsJson(IReadOnlyDictionary<int, double> d) =>
        new(d.Select(p => KeyValuePair.Create(p.Key.ToString(CultureInfo.InvariantCulture), (JsonNode?)p.Value)));
    var salience = new JsonObject();
    foreach (var mode in new[] { RetrievalScoreMode.Additive, RetrievalScoreMode.Standardized })
    {
        var r = SalienceDiagnostics.Run(stores ?? corpus, mode, scored: scored);
        salience[WireName.Of(mode)] = new JsonObject
        {
            ["auc"] = new JsonObject(r.Auc.Select(p => KeyValuePair.Create(p.Key, (JsonNode?)p.Value))),
            ["conditions"] = new JsonObject(r.Conditions.Select(p => KeyValuePair.Create(p.Key, (JsonNode?)new JsonObject
            {
                ["recall"] = KsJson(p.Value.Recall), ["hitScoreMean"] = p.Value.HitScoreMean, ["evidenceSurvival"] = p.Value.EvidenceSurvival,
                ["prunedTotal"] = p.Value.PrunedTotal, ["poolSize"] = p.Value.PoolSize,
            }))),
        };
    }
    Write("salience-sources.json", new JsonObject
    {
        ["experiment"] = "salience source (oracle / predicted / shuffled) × gating ON/OFF, plus ON without selective consolidation; macro recall@K",
        ["byScoreMode"] = salience,
    });

    if (stores is not null)
        return; // the tables of experiments/plans/2026-10-27-p3-answerable-tables.md stop here; Table 8 does not depend on the question set

    var leak = SalienceLeakageAudit.Run(corpus);
    Write("salience-leakage-audit.json", new JsonObject
    {
        ["experiment"] = "nested cross-validation audit of the learned salience model: standardisation and feature-selection leakage",
        ["rows"] = leak.Rows, ["positives"] = leak.Positives, ["features"] = leak.Features,
        ["pooledAuc"] = new JsonObject { ["locvOriginal"] = leak.LocvOriginal, ["locvTrainStd"] = leak.LocvTrainStd, ["nestedTrain"] = leak.Nested },
        ["leak"] = new JsonObject { ["standardization"] = leak.LocvOriginal - leak.LocvTrainStd, ["featureSelection"] = leak.LocvTrainStd - leak.Nested },
        ["folds"] = new JsonArray([.. leak.Folds.Select(f => (JsonNode)new JsonObject
        {
            ["fold"] = f.Fold, ["auc"] = f.Auc, ["selected"] = new JsonArray([.. f.Selected.Select(n => (JsonNode)n)]),
        })]),
    });

    Write("metric-definitions.json", MetricDefinitionsReport(corpus));
}

static string FindRoot()
{
    var dir = new DirectoryInfo(Directory.GetCurrentDirectory());
    while (dir is not null && !File.Exists(Path.Combine(dir.FullName, "Aijade.slnx")))
        dir = dir.Parent;
    return dir?.FullName ?? throw new InvalidOperationException("run inside the AIJADE-next checkout");
}
