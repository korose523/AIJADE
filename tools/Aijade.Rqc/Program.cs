using Aijade.Research.RqC;

// RQ-C 2×2 harness: dotnet run --project tools/Aijade.Rqc -- [--backend mock|ollama] [--model NAME] [...]; --help lists the flags.
// Device qualification of the P2-A control standard: dotnet run --project tools/Aijade.Rqc -- qualify --model NAME [...].
if (args.Contains("--help") || args.Contains("-h"))
{
    Console.Out.Write(RqcRunner.HelpText);
    return 0;
}
try
{
    if (args.Length > 0 && args[0] == "qualify")
    {
        var qualification = QualificationOptions.Parse(args[1..]);
        var (dir, receipt, pass) = await Qualification.RunAsync(qualification, log: Console.Out);
        Console.Out.WriteLine($"verdict={receipt["verdict"]}  configuration={qualification.ConfigurationId}");
        Console.Out.WriteLine($"withinLoad={receipt["comparison"]?["withinLoad"]?["identical"]}  acrossLoads={receipt["comparison"]?["acrossLoads"]?["identical"]}  " +
            $"firstCallDifferences={receipt["comparison"]?["firstCall"]?["differences"]}  openSampling={receipt["openSampling"]?["distinctReplies"]} distinct");
        Console.Out.WriteLine($"receipt: {dir}/receipt.json");
        return pass ? 0 : 1;
    }
    if (args.Length > 0 && args[0] == "select")
    {
        var selection = SelectionOptions.Parse(args[1..]);
        var (dir, report) = Selection.Run(selection, Console.Out);
        var design = report["design"]!;
        Console.Out.WriteLine($"N={design["N"]} T={design["T"]} q={design["q"]} p={design["p"]} expectedHalfWidth={design["expectedHalfWidth"]} meetsTarget={design["meetsTarget"]}");
        Console.Out.WriteLine($"artifacts: {dir}/{{selection.json,selected-tasks.txt}}");
        return 0;
    }
    if (args.Length > 0 && args[0] == "pilot")
    {
        var pilot = PilotOptions.Parse(args[1..]);
        var (dir, pilotSummary) = await Pilot.RunAsync(pilot, log: Console.Out);
        Console.Out.WriteLine($"tasks={pilotSummary["tasksRecorded"]} generations={pilotSummary["generations"]}");
        Console.Out.WriteLine($"allUsable={pilotSummary["allUsable"]} noneUsable={pilotSummary["noneUsable"]}");
        Console.Out.WriteLine($"artifacts: {dir}/{{pilot.jsonl,summary.json}}");
        return 0;
    }
    var cfg = RqcCliConfig.Parse(args);
    var (outDir, summary) = await RqcRunner.RunAsync(cfg, log: Console.Out);
    Console.Out.WriteLine($"runId={cfg.RunId} fingerprint={cfg.Fingerprint()} mode={summary["mode"]}");
    Console.Out.WriteLine($"degeneracy: {summary["degeneracy"]?["note"]}");
    Console.Out.WriteLine($"artifacts: {outDir}/{{trials.jsonl,summary.json}}");
    return 0;
}
catch (Exception e) when (e is ArgumentException or IOException or InvalidDataException or InvalidOperationException or System.Text.Json.JsonException)
{
    Console.Error.WriteLine($"FATAL: {e.Message}");
    return 1;
}
