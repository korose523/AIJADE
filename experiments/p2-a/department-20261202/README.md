# P2-A on the department computer: run record

**Started** 2 December 2026, 13:20 local time, on the machine used for P2-R on 24 November 2026. The control standard is
`experiments/plans/2026-12-01-p2-a-department-control-standard.md`, pushed as `2591136` with its two logistics fields filled.
This record lists every code change, the gate receipt, the qualification receipt and every deviation from the plan.

No host name, allocation name or personal name of a department member appears in this record. The gate receipt does carry
the machine name and is therefore retained here, not published.

## 1 Code changes, in the order the standard fixes

All four are in `e4c78ba`, written after the standard was pushed and before any model was called for P2-A.

| # | Change | File | What it does |
|---|---|---|---|
| 1 | the discarding warm-up is withdrawn | `tools/Aijade.Substrate/Program.cs` | off unless `--warmup` asks; the 24 November default sent one request and discarded the reply, which is the reply the standard measures |
| 2 | the exclusivity check is repaired | `experiments/p2-a/department-20261202/W4-exclusivity-gate.ps1` | TOOL-28 to TOOL-33, see section 3 |
| 3 | the qualification is implemented | `src/Aijade.Research/RqC/Qualification.cs`, `tools/Aijade.Rqc/Program.cs` | section 1 of the standard, as `qualify` |
| 4 | every call is recorded | `src/Aijade.Research/RqC/Backends.cs`, `RqcRunner.cs` | `calls.jsonl`, section 3 of the standard |

The step-2 script is new rather than a patch of the 24 November file, because that file's structure is what the defects are:
the receipt was written only under `-Out`, the event queries failed open, and the process check skipped every row. The
retained copy of the 24 November file is unchanged.

### The sequence the qualification sends

Positions 1 to 5 are the first five requests the run itself sends, built by the run's own prompt builder on the run's own
first trial. Position 6 is a verification request built by the same builder from the bank's reference solution, added
because the first five requests of a run whose first condition has self-verification off are five generations, and the
configuration's verifier template would otherwise not be inside the sequence at all.

The run's own warm-up request is kept and is each load's first call. It is recorded in full, because the standard measures
that reply rather than discarding it.

### The open-sampling control asks for prose

The control's first version sent the warm-up prompt, "Reply with the single word READY." A one-word reply cannot diverge
however open the sampling is, and the smoke test showed it: two requests at temperature 1 returned the same word. The
control now asks for about 120 words of connected prose, which is what the substrate tool's control uses. The smoke test
then returned two distinct replies. This is recorded because a control that cannot fail is not a control.

## 2 Gate receipts

| Phase | Receipt | Verdict | SHA-256 |
|---|---|---|---|
| before the qualification | `receipts/W4-qualification-20261202-132214.json` | PASS | `ff9ebc622549ee8b74b59a7805aaf91691bfd7edbe229b7c1228d6337bda973f` |
| before the main run | pending | | |

Both readings of the window are in the receipt. The strict 24-hour reading counts 1 event: the WHEA 17 of 13:13:24, nineteen
seconds after the 13:13:05 boot. The window reading starts at that event and finds nothing after it. The strict count is
reported unchanged beside the window reading so that neither is hidden.

## 3 What the gate now does that it did not

- **TOOL-28.** The window starts at the last hardware-error event of the boot itself; that event is listed as disclosed
  history; anything after it fails; the strict 24-hour count is reported beside it.
- **TOOL-29.** Per-process GPU memory comes from `Win32_PerfFormattedData_GPUPerformanceCounters_GPUProcessMemory`, not
  from nvidia-smi's `[N/A]`. A process above 256 MiB is a finding, a process whose size cannot be read is a finding, and
  another Ollama process is a finding. The first run of the repaired gate failed on five desktop processes of 19 to 51 MiB
  (Copilot, two Edge WebView hosts, GameViewer, ShellExperienceHost); that threshold is why the receipt now separates them
  from a compute consumer instead of treating a browser tab as a second training job.
- **TOOL-30.** An established connection to the research port is a finding, and local clients are taken from connections
  whose remote port is the research port.
- **TOOL-31.** Both worklist models are accepted; empty rows are filtered.
- **TOOL-32.** Only "no matching events" counts as an empty result; every other query error is a finding.
- **TOOL-33.** The receipt is always written, without a byte-order mark.

## 4 Deviations, disclosed

1. **The window reading of the gate.** The standard says this reading needs the supervisor's agreement. The reply had not
   arrived when the run started; the author fixed the arrangement on 2 December 2026 and directed the run to start, so it
   is recorded as the author's arrangement and disclosed here. Every boot of this machine logs a WHEA 17 within twenty
   seconds, so a gate that looks back a fixed 24 hours from the moment of the check can never pass, and the alternative was
   not to run at all.
2. **The plan's PDF and the supervisor's reply.** The plan of 18 November says the revised plan goes to the supervisor
   before the pilot or main run, and the control standard's section 6 says its PDF is sent before code is written. The PDF
   pipeline is bound to macOS; the record is pushed as Markdown and the PDF is outstanding. The author directed the run to
   start.
3. **The bank path.** The 422-task bank in the checkout holds `manifest.json` but not its `cases/` and `references/` trees.
   The run uses the locked copy at `.research/cache/aijade-p2a-executable-20261111/bank-02/`, whose manifest SHA-256 is
   `5592614a78d6e9ca0ecd19ab3684cbd455880aba7a0ecafe4689a73a19dab2bf`, the same value the checkout's manifest carries and
   the value `input-lock.json` fixes. The receipt records the hash, not the path.

## 5 Qualification

Pending. The two configurations are `llama3.1:8b` with template A and with template B; three loads, five passes, six
positions, then the open-sampling control.

## 6 Stage 2: the difficulty pilot

Pending. Stage 2 generates on all 422 tasks at three temperatures and needs no verifier; it is the stage that measures how
often the first candidate is usable and how often distinct candidates arise.
