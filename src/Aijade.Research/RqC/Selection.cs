using System.Globalization;
using System.Text.Json.Nodes;

using Aijade.Core.Random;

namespace Aijade.Research.RqC;

// Stage 4 of the P2-A plan: task selection. The development/selection split is drawn first, with the master seed, so that no
// task whose candidate shaped the design can enter an estimate; then the selection pool keeps only the tasks whose pilot
// candidates are neither all usable nor all unusable. What is left is N, and N fixes T through the plan's exposure rule
// (every task reaches q slots of 12 per trial).
//
// The tool decides nothing: the seed, the development share, q and the target are parameters, and the numbers it reports are
// the consequence of those parameters on the pilot that was measured.

public sealed record SelectionOptions
{
    public string Pilot { get; init; } = "experiments/p2-a/difficulty-pilot/pilot.jsonl";
    public string Out { get; init; } = "experiments/p2-a/selection";
    public uint Seed { get; init; } = Preregistration.Seed;
    public double DevelopmentShare { get; init; } = 0.2;
    public int Q { get; init; } = 8;
    public int SlotsPerTrial { get; init; } = Preregistration.NTasks;
    public double TargetHalfWidth { get; init; } = 0.15;
    public double AnchorTasks { get; init; } = 5;
    public double AnchorHalfWidth { get; init; } = 0.421;

    public static SelectionOptions Parse(IReadOnlyList<string> argv)
    {
        var o = new SelectionOptions();
        for (var i = 0; i < argv.Count; i++)
        {
            var a = argv[i];
            string Next() => i + 1 < argv.Count ? argv[++i] : throw new ArgumentException($"Missing value for {a}");
            int Int() => int.Parse(Next(), CultureInfo.InvariantCulture);
            double Dbl() => double.Parse(Next(), CultureInfo.InvariantCulture);
            o = a switch
            {
                "--pilot" => o with { Pilot = Next() },
                "--out" => o with { Out = Next() },
                "--seed" => o with { Seed = uint.Parse(Next(), CultureInfo.InvariantCulture) },
                "--dev-share" => o with { DevelopmentShare = Dbl() },
                "--q" => o with { Q = Int() },
                "--slots" => o with { SlotsPerTrial = Int() },
                "--target" => o with { TargetHalfWidth = Dbl() },
                _ => throw new ArgumentException($"Unknown argument: {a}"),
            };
        }
        if (o.DevelopmentShare is < 0 or >= 1)
            throw new ArgumentException("--dev-share must be in [0, 1)");
        if (o.Q < 1 || o.SlotsPerTrial < 1)
            throw new ArgumentException("--q and --slots must be positive");
        return o;
    }
}

public static class Selection
{
    public const string Schema = "aijade.p2-a.task-selection.v1";

    /// <summary>The plan's split: a seeded permutation of the ported tasks, the first share of it development.</summary>
    public static (IReadOnlyList<string> Development, IReadOnlyList<string> Pool) Split(IReadOnlyList<string> taskIds, uint seed, double share)
    {
        var order = taskIds.ToArray();
        var rng = new Mulberry32(seed);
        for (var i = 0; i < order.Length - 1; i++)
        {
            var j = i + (int)Math.Floor(rng.Next() * (order.Length - i));
            (order[i], order[j]) = (order[j], order[i]);
        }
        var count = (int)Math.Round(order.Length * share, MidpointRounding.AwayFromZero);
        return (order.Take(count).ToArray(), order.Skip(count).ToArray());
    }

    public static (string Dir, JsonObject Report) Run(SelectionOptions o, TextWriter? log = null)
    {
        var rows = File.ReadLines(o.Pilot).Where(l => l.Length > 0).Select(l => JsonNode.Parse(l)!.AsObject()).ToList();
        var usable = rows.ToDictionary(r => r["taskId"]!.GetValue<string>(),
            r => r["usable"]!.AsArray().Select(v => v!.GetValue<bool>()).ToArray(), StringComparer.Ordinal);
        var order = rows.Select(r => r["taskId"]!.GetValue<string>()).ToList();

        var (development, pool) = Split(order, o.Seed, o.DevelopmentShare);
        var devSet = development.ToHashSet(StringComparer.Ordinal);

        bool AllUsable(string id) => usable[id].All(v => v);
        bool NoneUsable(string id) => usable[id].All(v => !v);

        var selected = pool.Where(id => !AllUsable(id) && !NoneUsable(id)).ToList();
        var droppedAll = pool.Count(AllUsable);
        var droppedNone = pool.Count(NoneUsable);
        var n = selected.Count;

        // p: the share of selected tasks whose candidate at the run's decoding temperature is unusable. The pilot's first
        // temperature is the run's (greedy), so this is the share that can carry a false pass in the main run.
        var carriers = selected.Count(id => !usable[id][0]);
        var p = n == 0 ? double.NaN : (double)carriers / n;

        // T: smallest number of trials with floor(slots * T / N) >= q.
        var trials = n == 0 ? 0 : (int)Math.Ceiling((double)o.Q * n / o.SlotsPerTrial);
        var exposure = n == 0 ? 0 : (o.SlotsPerTrial * trials) / n;

        // Expected half-width, scaled from the archived anchor by the square root of the number of carrying tasks.
        var expectedCarriers = p * n;
        var expectedHalfWidth = expectedCarriers <= 0 ? double.NaN
            : o.AnchorHalfWidth * Math.Sqrt(o.AnchorTasks / expectedCarriers);
        var neededForTarget = double.IsNaN(p) || p <= 0 ? double.NaN : Math.Ceiling(39 / p);

        var report = new JsonObject
        {
            ["schema"] = Schema,
            ["pilot"] = o.Pilot,
            ["split"] = new JsonObject
            {
                ["seed"] = o.Seed, ["developmentShare"] = o.DevelopmentShare,
                ["portedTasks"] = order.Count, ["development"] = development.Count, ["pool"] = pool.Count,
                ["rule"] = "seeded Fisher-Yates permutation of the ported tasks; the first round(share * n) are development",
            },
            ["selection"] = new JsonObject
            {
                ["rule"] = "the pool keeps the tasks whose pilot candidates are neither all usable nor all unusable",
                ["poolAllUsable"] = droppedAll, ["poolNoneUsable"] = droppedNone,
                ["selected"] = n,
            },
            ["design"] = new JsonObject
            {
                ["N"] = n, ["q"] = o.Q, ["slotsPerTrial"] = o.SlotsPerTrial, ["T"] = trials,
                ["meanExposurePerTaskPerRound"] = exposure,
                ["p"] = double.IsNaN(p) ? null : p,
                ["carriers"] = carriers,
                ["tasksNeededForTarget"] = double.IsNaN(neededForTarget) ? null : neededForTarget,
                ["targetHalfWidth"] = o.TargetHalfWidth,
                ["expectedHalfWidth"] = double.IsNaN(expectedHalfWidth) ? null : Math.Round(expectedHalfWidth, 3),
                ["meetsTarget"] = !double.IsNaN(expectedHalfWidth) && expectedHalfWidth <= o.TargetHalfWidth,
                ["anchor"] = new JsonObject { ["tasks"] = o.AnchorTasks, ["halfWidth"] = o.AnchorHalfWidth,
                    ["source"] = "the existing bench with the re-scored labels: 39/115, BCa [0.000, 0.760], larger half-width 0.421, unusable skills from 5 tasks" },
                ["scaling"] = "half-width is taken to fall with the square root of the number of tasks carrying an unusable skill",
            },
            ["selectedTasks"] = new JsonArray(selected.Select(id => (JsonNode)JsonValue.Create(id)!).ToArray()),
            ["gitHash"] = RqcRunner.GitHash(),
        };

        Directory.CreateDirectory(o.Out);
        File.WriteAllText(Path.Combine(o.Out, "selection.json"),
            report.ToJsonString(new System.Text.Json.JsonSerializerOptions { WriteIndented = true }) + "\n");
        File.WriteAllText(Path.Combine(o.Out, "selected-tasks.txt"), string.Join("\n", selected) + "\n");
        log?.WriteLine($"[selection] dev {development.Count}  pool {pool.Count}  selected {n}  carriers {carriers}  p {p:F3}  T {trials}  expected half-width {expectedHalfWidth:F3}");
        return (Path.GetFullPath(o.Out), report);
    }
}
