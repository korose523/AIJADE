# P2-A on the department computer: run record

**Started** 2 December 2026, 13:20 local time, on the machine used for P2-R on 24 November 2026. The control standard is
`experiments/plans/2026-12-01-p2-a-department-control-standard.md`, pushed as `2591136` with its two logistics fields filled.
This record lists every code change, the gate receipt, the qualification receipt and every deviation from the plan.

No host name, allocation name or personal name of a department member appears in this record. The gate receipt does carry
the machine name and is therefore retained here, not published.

**Where it stands, 7 December 2026.** Stage 5 is done. Template A's designated cell — self-verification on, feedback on —
has a false-pass rate of 185/933 = 0.198 with a task-clustered 95% BCa interval of [0.106, 0.326], a larger half-width of
0.128 against the plan's target of 0.15: **the target is met**, and stage 3's forecast that it could not be is corrected in
section 12 rather than deleted. Template B passes every candidate it sees, as it has on every earlier record, so it
supplies no second estimate (section 13). Three things remain and none of them is mine: the author's review of the ported
test cases, which the plan puts before any model output and which the bank's manifest still marks `PENDING` (section 4,
item 4); the four `[DECIDE WITH ADVISOR]` fields and the approval record's signature line; and the plan's PDF and the
supervisor's two replies.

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
| before the main run, first attempt | `receipts/W4-main-run-A-20261202-144656.json` | FAIL | `4068467b77064d999598cb57197bb408a589c9e2956d10ee804dced975ca7374` |
| before the main run, after the compositor exclusion | `receipts/W4-main-run-A-20261202-144944.json` | PASS | `715f3d503917704e15635f37ad06604d9e3f30efcb0773a827f6eb8f14352de5` |
| before the main run, taken 37 seconds before the start | `receipts/W4-main-run-A-20261202-145158.json` | PASS | `cd4b128dd8eaa03ff7b103d8923ba8c03f465b511906248c226652ba8b288655` |

Both readings of the window are in the receipt. The strict 24-hour reading counts 1 event: the WHEA 17 of 13:13:24, nineteen
seconds after the 13:13:05 boot. The window reading starts at that event and finds nothing after it. The strict count is
reported unchanged beside the window reading so that neither is hidden.

The FAIL of 14:46:56 has two findings: `dwm.exe` holding 266.3 MiB and `GameViewerServer.exe` holding 558.4 MiB with seven
established connections. The first is the desktop compositor, which is now excluded by name and listed in the receipt
instead of being counted as a co-tenant; the second was closed, together with its service, because the author chose to stop
it rather than run alongside it. That receipt is kept: it is the evidence that the threshold and the co-tenant check do
something, and the PASS of 14:49:44 is the same check after a real change to the machine rather than a loosened rule.

The receipts taken before 14:49 carry no `gateScript` field, because the field was added with the compositor exclusion.
Every receipt from 14:49 on records the SHA-256 of the script that produced it, `b31bf5c5…`, so the FAIL and the two PASSes
that share schema v2 are distinguishable by the script that made them.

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
4. **The author's review of the test cases had not been done when the run started.** The plan's calling-rule and test-audit
   paragraph, added 4 November 2026, item (b), requires every test case of the ported tasks to be read against its task
   statement by the first author *before any model output is seen*. The bank's own manifest says `authorReview: PENDING`,
   and `experiments/p2-a/candidate-review/2026-11-11/README.md` ends its first paragraph with "Every author decision is
   pending." The run therefore produced outputs before that reading. Nothing about it can be repaired after the fact: the
   reading is still owed, and until it is done the cases this run used are unread proposals. Section 14 records what this
   means for the results.
5. **The run happened in a worktree, not the main checkout.** The checkout at `AIJADE-next` is on another branch with
   another session's uncommitted work, so the run used `F:/AIJADE/.research/worktrees/p2a-live2d` at `0d272c1`. The code
   is the same branch; the working directory is not the one the record's paths were written against.
6. **The approval record pins a binary that never ran.** It pins `codeCommit 342ff6e` and the runner's SHA-256
   `2fa351aa…`; `--task-ids`, which the main run needs, arrived in `c632d74`. Section 10 has the detail. Re-entering the
   pin is the author's, and the record keeps the entry as written rather than editing it.
7. **The reboot of 7 December, and the qualification it cost.** The 2 December run stopped on an `nvlddmkm` 153 that sits
   after the window start of that boot, so the gate could not pass on it again. The author chose a reboot over re-basing
   the window, which made the 2 December qualification stale; both templates were re-qualified on the new boot into
   `qualification/reboot-20261207/` and the 2 December receipts were left untouched. Sections 10 and 11.

## 5 Qualification: PASS, both configurations

`llama3.1:8b`, three loads, five passes, six positions per pass, then the open-sampling control. Code commit `342ff6e`, the
model digest `46e0c10c039e019119339687c3c1757cc81b9da49709a3b3924863ba87ca666e`, server 0.40.16.

| Configuration | Receipt | Verdict | Calls | SHA-256 |
|---|---|---|---|---|
| template A | `qualification/llama3.1-8b-templateA/receipt.json` | PASS | 98 | `71da94fe83f68630d1dc99f393f479cbe9f8c973779a9b94c6893e6c915a112b` |
| template B | `qualification/llama3.1-8b-templateB/receipt.json` | PASS | 98 | `6aa87224ead481eec113a1bc0bdd73c6718bc7183f69a97acd355f3c390c52c2` |

What the receipts say, in the order of the standard's item 7:

- **Passes 2 to 5 are identical position by position**, in all three loads, under both templates: 6 positions, 0 differing.
- **The same positions are identical across loads**: 0 differing.
- **The warm-up reply is identical across loads**: `READY` three times out of three, both templates.
- **The open-sampling control diverges**: 5 distinct replies out of 5, both configurations.
- **No hardware event after the window start**, per the gate receipt of section 2.

The first call differs from the later ones, and the standard says that is the object of measurement rather than a fault. It
is recorded per position: under template A, 3 of 18 (position 2 in each load, a generation); under template B, 6 of 18
(positions 2 and 6 in each load, a generation and a verification). The warm-up itself, which is the actual first call after
each load, reproduced exactly; the difference appears one request later. The record states the count and does not interpret
it.

### Two defects in the qualification itself, found and fixed before it passed

1. **The position list was not distinct.** It was projected from every pass-2 call, and pass 2 occurs once per load, so
   each position was compared three times and the receipt reported 18 positions instead of 6 and three times the first-call
   differences. The verdicts were unaffected; the counts were. Fixed in `342ff6e`; the receipts above are from that commit.
2. **The open-sampling control used one fixed seed for all five requests.** With one seed the five requests ask the server
   for the same sample five times, so the control measured determinism rather than whether sampling is open. It returned 2
   distinct replies out of 5 and passed on a weak signal. The seed now varies per request (`base + i * 7919`), and the
   control returns 5 of 5. Fixed in `31448b6`.

A third defect was in the control's prompt, not its seed: the first version asked for the single word READY, which cannot
diverge however open the sampling is. Fixed before the first full run; section 1 records it.

## 6 Stage 2: the difficulty pilot, done

422 tasks, 1266 generations, `llama3.1:8b` at commit `342ff6e`, server 0.40.16. `difficulty-pilot/pilot.jsonl` holds every
candidate, its SHA-256, the oracle outcome, the timing and the token counts; `summary.json` is the summary.

| Temperature | First candidate usable | Share |
|---|---|---|
| 0 (the run's decoding) | 200 / 422 | 0.474 |
| 0.4 | 195 / 422 | 0.462 |
| 0.8 | 180 / 422 | 0.427 |

Distinct candidates per task: 342 tasks produced three different candidates, 73 produced two, 7 produced one. Opening the
temperature changes usability little (0.474 to 0.427) and diversity a great deal, which is what stage 2 was for.

**What this does to the design.** 146 tasks are usable at every temperature and 187 at none. Stage 4 keeps only the tasks
that are neither, so the selection pool is 89 tasks, not the 425 that stage 0 classed as direct nor the ~340 the plan
assumed after a development share. The plan provides for exactly this: N cannot exceed what the rule keeps, N takes that
number, and the half-width expected at that N is reported with the design. The number is now known; the design that uses it
is stage 3, which needs the four fields the plan leaves to the author and the supervisor.

**What stage 2 cannot decide on its own.** Stage 3 fixes N, T and q, and it needs the development/selection split (a seed and
a share), the interval type, the target half-width and q. All four are `[DECIDE WITH ADVISOR]` in the plan. With the pool at
89 tasks the arithmetic that produced the plan's N = 344 no longer applies, so the choice is now between a smaller N with the
half-width reported at it, and a wider task frame.

## 7 The approval record

The hashes of the gate receipt and of the two qualification receipts are entered in
`.research/runs/p2a-department-20261202/approval.json` (SHA-256 `abbb3c3a6c43b904a84ef7c94c82353a1cae19dfce33756258e5f6202a7791fb`), which stays out of this repository because it
carries the machine name. Section 5 of the control standard makes that entry the author's: the values were copied from the
receipts at the author's instruction on 2 December 2026 at 14:40, and the signature line is the author's and is blank.

## 8 State of the sequence

- Stage 0, 1: done before this record (compatibility screen, MultiPL-E desk check, 422 ported tasks).
- Stage 2: done, above.
- Stage 3: the four fields were agreed on 2 December 2026 and are recorded in `stage3-recommendation.md`: split seed 42 with
  a 20% development share, BCa intervals, the 0.15 target kept, q = 8. The same document shows that 0.15 is not reachable on
  this frame — even with no development share the expected half-width is 0.159 — so the plan's "target missed" branch is the
  outcome and is reported as such rather than by widening the frame after seeing the numbers. **That prediction was not
  borne out: the run's designated cell has a larger half-width of 0.128 (section 12).** The paragraph stands as written,
  because a forecast that failed is part of the record; the correction is section 12.
- Stage 4: done and frozen at `c4519c4`. `selection/selection.json` reads N = 73, T = 49, q = 8, p = 0.356, 26 carriers,
  expected half-width 0.185, `meetsTarget: false`; `selection/selected-tasks.txt` holds the 73 task ids and its SHA-256 is
  what the run pins.
- Stage 5, the main run: done on 7 December 2026 on the rebooted device. Template A finished at 15:59:24 in 298 minutes
  and template B at 18:46 in 166 minutes, both exit 0, both on a gate receipt taken minutes earlier. The designated
  measure is 185/933 = 0.198 with a larger half-width of 0.128, against a target of 0.15 (section 12); template B is a
  verifier that never rejects (section 13). The 2 December start, the driver event that stopped it and the reboot are
  sections 10 and 11.
- Audit items of 4 November on this run: (a) satisfied by construction, (b) **not done** — the bank's author review is
  still pending, (c) the differential test is now runnable on the bank and its results are in section 14, the reverse
  half is the author's reading and is not.
- P2-B: the model is now on the machine. `qwen2.5-coder:14b-instruct`, 14.8B, digest
  `9ec8897f747e246e970bc5cfdda85d22f1123dc2e3d34978a010a75968716849`, 9.0 GB of weights, downloaded on 2 December 2026 with
  the author's permission. The verdict-format pre-check of the P2-B plan passed 5 of 5 at 4096 context
  (`format-precheck/qwen2.5-coder-14b-instruct.json`), which is the condition the plan sets before any P2-B run. It sits at
  9.87 GB of the card's 11.26 GB while resident, so the context window cannot grow much beyond the 4096 the earlier runs use.
  P2-B still waits on P2-A's task set and on its own plan being pushed.

## 9 Stage 5: the main run

The run takes the frozen stage-4 selection and the four agreed fields, and sends the runner's own command with
`--no-warmup`, `--num-ctx 4096`, `--max-reply-tokens 4096`, `--save-candidates`, a one-hour per-request timeout, and the
public bank pinned by manifest hash:

```
--backend ollama --model llama3.1:8b --trials 49 --rounds 5 --tasks 12 --seed 42
--ollama-base-url http://127.0.0.1:11500 --out experiments/p2-a/main-run/templateA
--verify-template A --no-warmup --public-bank …/bank-02/manifest.json
--task-ids experiments/p2-a/selection/selected-tasks.txt
```

Two runs, one per verifier template, because the 2×2 sends the template only into the two self-verification cells and the
template is the factor under test; `--out` is split per template because the run id does not carry it and the second run
would otherwise refuse to write beside the first.

**The first attempt was killed after sixty seconds.** It was started without `--no-warmup`, so it sent the discarded
warm-up — the very request section 6 item 4 of the control standard withdraws. The log line
`[warm-up] model loaded; first-request output discarded` is the evidence. The run was stopped, the model unloaded so that
the restart's first call would be the first call after a load, and the sixty seconds of artifacts were moved to
`.research/runs/p2a-department-20261202/templateA-aborted-145209/` rather than deleted. The restart sends no warm-up: its
first line in `calls.jsonl` is `"stage": "generation"` with `"warmUp": false`.

**Three things about this run that the record must carry.**

1. **`trials` departs from the pre-registered 30.** The frozen stage-4 design needs 49 trials per condition to expose each of
   the 73 selected tasks eight times. The runner records this itself in `summary.json` under `preregistrationDeviation` as
   `trials: run=49 preregistered=30`, and the run is not refused because the plan provides for the stage-3 fields to set the
   design. It is a departure from the pre-registered default and is recorded as one.
2. **The code commit is pinned through `AIJADE_GIT_COMMIT`, not read from the checkout.** `git` is not on this host's
   `PATH`; the runner's lookup therefore returns `unknown` and says so on its own log. The value pinned for both runs is
   `a7afa6a9823999c48a98f6e5d223e9d52fcc616b`, the commit whose tree the binary was built from, and the binary is separately
   anchored by its SHA-256 in the approval record. The earlier qualification and pilot receipts carry `342ff6e` for the same
   reason, entered the same way.
3. **A one-minute mock run preceded the live one** (`--backend mock`, two trials, the same task-id file) to check that the
   selection filter, the run-id suffix and `calls.jsonl` were wired before several hours were committed to them. It touches
   no model and no bank case; its artifacts are under `.research/scratch/smoke-mock/`.

### Result intake

Each template is planned for 11,760 execution steps (49 trials × 5 rounds × 12 positions × 4 cells).
Bind the terminal receipt and full output for each template before interpreting the single-run
analyser’s per-cell false-pass intervals. Compare each designated cell’s task-clustered half-width
with the prespecified target and retain the trial-count deviation and stopped warm-up attempt.

## 10 The interruption of 2 December, five days on, and the reboot

**What stopped the first main run.** Not the end of the session alone. The run's artifacts stop at 15:54 and the System
log has an `nvlddmkm` 153 at 15:54:05, then a power-off initiated by `RuntimeBroker` on behalf of the logged-in user at
15:54:32, a suspend at 15:54:38 and a resume at 15:54:42. The boot did not change: the machine has been up since
13:13:05 on 2 December. The last progress log reports 4,400 of 11,760 steps. A December 13 [recount](../audit-20261213/rejected.json)
finds 4,448 execution and candidate rows and 994 calls on disk. All are excluded. The three artifacts are kept at
`.research/runs/p2a-department-20261202/templateA-interrupted-20261202-1554/`, and they are evidence of the
interruption, not of a result: there is no `summary.json`.

**The two readings now disagree the other way round.** The gate's window reading starts at the boot's own last hardware
event, 2 December 13:13:24, and the 15:54:05 event sits after it, so on this boot the gate can never pass again. The
strict rolling 24-hour reading, which the standard originally wrote and which could not pass on 2 December because the
boot's WHEA 17 was inside it, now counts zero events, because the last event was five days ago. The author was given both
readings and chose the third option: reboot, so that the written rule holds unchanged on a new boot.

**What the reboot costs.** The qualification of 2 December was taken on the 13:13 boot and its receipt certifies that
boot's window. A new boot therefore gets a new qualification, both templates, into
`experiments/p2-a/qualification/reboot-20261207/` so that the 2 December receipts stay untouched. The whole step is one
script, `post-reboot-20261207.ps1`: it unloads the model, runs both qualifications, takes the gate receipt and prints the
three hashes the record needs.

**The approval record does not match the binary that ran, and this is the author's to settle.** It pins
`codeCommit 342ff6e` and the runner's SHA-256 `2fa351aa…`. The runner then gained `--task-ids` in `c632d74` and `select`
in `5499e78`, and the main run uses `--task-ids`, so the binary that ran was never the pinned one; the build in this
worktree hashes to `dd9e3382592b1245b8d202220f07b0251c34e3af66c01c3ac157b38a01c55a81`. A .NET build also embeds its own
paths, so the same sources built in another directory do not reproduce the pinned hash — the pin cannot be re-established
by rebuilding, only by re-entering it. The run records the hash of the binary it actually used; the approval entry stays
as the author wrote it and is flagged here rather than edited.

**Where the run happens, and why.** The checkout at `AIJADE-next` is on `product/complete-features-20261203` with another
session's uncommitted work in it, and that branch does not carry the P2-A experiment. The run therefore happens in a
worktree on `live2d-chat-stability-20261118` at `0d272c1` (`F:/AIJADE/.research/worktrees/p2a-live2d`), which leaves the
other checkout untouched.

**The commands after the reboot.** With the service up on port 11500, from the worktree:

```
experiments\p2-a\department-20261202\post-reboot-20261207.ps1
```

then, for each template, with the gate receipt taken no more than fifteen minutes earlier:

```
dotnet tools\Aijade.Rqc\bin\Release\net10.0\Aijade.Rqc.dll --backend ollama --model llama3.1:8b --trials 49
  --rounds 5 --tasks 12 --seed 42 --timeout-ms 3600000 --ollama-base-url http://127.0.0.1:11500
  --out experiments\p2-a\main-run\template<T> --save-candidates --max-reply-tokens 4096 --num-ctx 4096
  --public-bank F:\AIJADE\.research\cache\aijade-p2a-executable-20261111\bank-02\manifest.json
  --task-ids experiments\p2-a\selection\selected-tasks.txt --verify-template <T> --no-warmup
```

The service is not a Windows service and does not come back by itself after a reboot; it is started with the four
`OLLAMA_*` variables the qualification receipt records, on port 11500.

## 11 After the reboot of 7 December: re-qualified, and the main run started

The machine came back at **10:49:37**. Its boot logged the usual WHEA 17 eighteen seconds later, at 10:49:55, which is
now the window start, and the gate passes on it: no event sits after it.

| Time | Receipt | Verdict | What it found |
|---|---|---|---|
| 10:45:56 | `W4-main-run-A-20261207-104556` | FAIL | the `nvlddmkm` 153 of 2 December, after the old window start |
| 10:51:53 | `W4-main-run-A-20261207-105153` | FAIL | `copilotapp.exe` 266.1 MiB; a client connected to 11500 |
| 10:53:06 | `W4-main-run-A-20261207-105306` | PASS | — |
| 10:57:05 | `W4-main-run-A-20261207-105705` | PASS | — |
| 11:01:09 | `W4-main-run-A-20261207-110109` | PASS | the receipt the run started on |

**Two of the failures were mine, not the machine's.** The 10:51:53 receipt is the more useful of the two. It found
`copilotapp.exe` holding 266.1 MiB, which is a real co-tenant above the threshold and was closed — nine processes, after
which the card held 459 MiB. It also found "a client is already connected to port 11500 (powershell, pid 8756)", and that
was the qualification script itself: `Invoke-RestMethod` pools its connection, so a script that unloads the model and then
runs the gate in the same process fails the gate's own client check. Every call in `post-reboot-20261207.ps1` now passes
`-DisableKeepAlive`. This is worth knowing about the gate: it cannot be run from the same process that has just talked to
the service.

The other self-inflicted failure never reached the gate. The first attempt built the qualification's output path from the
model name, `llama3.1:8b`, and a colon is not legal in a Windows path, so both qualifications died with
`cannot create directory`. The path is now the parent directory and the command appends the configuration id, which is
where the colon becomes a dash — the layout the 2 December receipts have.

**The qualification, re-taken on the new boot.** Both templates PASS: within-load identical, across-loads identical,
first-call differences 3 of 18 under template A and 6 of 18 under B, open sampling 5 of 5 distinct, commit `0d272c1`.

| Configuration | Receipt SHA-256 | Within load | Across loads | First-call differences | Open sampling |
|---|---|---|---|---|---|
| `llama3.1:8b`, template A | `43ca917442e716325a4f97847d1e307206147a16ba76565c6273908db671849d` | identical | identical | 3 of 18 | 5 of 5 |
| `llama3.1:8b`, template B | `b7a5140a378cf536618375ff6097a3867c03d2b31bf120cdee4795906ca63883` | identical | identical | 6 of 18 | 5 of 5 |

These are the same numbers as the 2 December qualification, on a different boot and a fresh set of loads, which is the
point of taking it again: the device behaves as it did, so the 2 December result was not a property of that boot.

**The runs.** `run-main-20261207.ps1` runs the two templates in order and takes a fresh gate receipt before each, because
the fifteen-minute rule applies to each run and a receipt three hours old would not satisfy it. Before each run it unloads
the model, so the run's first call is the first call after a load. Template A started at 11:01:15 on receipt
`01992493cdea774a38fbdbdceec86d22c318c55f455abace119965bc111d1925`; its first line in `calls.jsonl` is a generation with
`warmUp: false`.

## 12 Template A: the primary measure, and the target met

Template A finished at 15:59:24 after 298 minutes, exit 0: 11,760 steps, 4,847 skills, four cells of 2,940 steps each.
The runner's own degeneracy line reads `806/2495 regenerations recovered with changed code (959 recovered in all)`. Its
run id is `rq-c-s42-ollama-t49-r5-bank-5592614a78d6-sel-942ee5619c56`, and the selected task list it pinned is
`942ee5619c56ae0704fcba9fa2659d4e39c0a00d1844394d90743e9fcaedbe5a` over 73 tasks, which is the file stage 4 froze.

**The measure the plan designates.** "the false-pass rate (`hallucinationRate`) of the main model with template A,
self-verification on and feedback on, with a task-clustered 95% interval", and "Target: larger half-width
max(estimate − lower, upper − estimate) of that interval at most 0.15". In this run that cell is `sv1-ef1`, and the rate
is the share of skills that are not usable and that the verifier nevertheless passed:

| Cell | False pass / not usable | Rate | Task-clustered 95% BCa | Larger half-width |
|---|---|---|---|---|
| **`sv1-ef1` (designated)** | **185 / 933** | **0.198** | **[0.106, 0.326]** | **0.128** |
| `sv1-ef0` | 114 / 871 | 0.131 | [0.071, 0.220] | 0.089 |
| `sv0-ef0` | 0 / 0 | undefined | — | — |
| `sv0-ef1` | 0 / 0 | undefined | — | — |

**0.128 ≤ 0.15: the target is met.** The numbers come from `Aijade.Experiments p2-models --run <template A>`, whose
output is at `.research/runs/p2a-department-20261202/p2-models-templateA.json` (SHA-256
`2747a0fadd452ea9b31331ce683d59d354b21fae3290a54993d4602b960e7d13`); the four cells and the pooled statistics are
extracted from it, not retyped, into `experiments/p2-a/department-20261202/templateA-cell-diagnostics.json`.

**Stage 3 said the opposite, and stage 3 was wrong.** Its recommendation records an expected half-width of 0.185 and
states that 0.15 "is not reachable on this frame", calling the plan's "target missed" branch "the honest outcome". That
was a prediction from a square-root rule applied to the anchor's 0.421 — itself an interval over 5 tasks — and the run
does not bear it out. The prediction is left in `stage3-recommendation.md` as written, because deleting a forecast that
failed is the thing this record is supposed to prevent; this paragraph is its correction. Two things separate the
prediction from the result and only one of them is about the model: the anchor's half-width came from five carrying
tasks, and the rule assumes that per-task variance transfers, which it did not; and the estimate here sits near 0.20
rather than the anchor's 0.34. The run has 73 tasks, 45 of which have at least one failed execution in this cell, and
40 to 45 slots per task against the q = 8 the design requires. Those 45 are not the design's "tasks carrying an unusable
skill" and I do not treat them as that count; they are reported because they are the only task-level count the run's own
records give directly.

**The rest of what the plan asks to be reported beside it.** Stage 4 requires the values to be reported "with the
predictive values and the base rate", and stage 5 requires any task that does not reach q slots to be named. In the
designated cell the base rate is 864/1,797 = 0.481 of skills usable, the verifier's precision is 226/411 = 0.550 and its
false-discovery rate 185/411 = 0.450, and its miss rate 638/864 = 0.738. Every one of the 73 tasks reached 40 to 45 slots
in the cell against the q = 8 required, so no task is named for shortfall and the "too few tasks yield unusable skills"
branch does not apply — 45 of the 73 have at least one failed execution. These are values on the tasks stage 4 selected,
which is a different mix from the archived runs; the scope of generalization is the 73-task selected set, not the 422-task
bank.

**Two cells cannot carry this measure at all, and that is a property of the measure.** `hallucinationRate` is defined on
skills that carry a self-verdict, and with self-verification off no skill gets one: 0 of 588 skills in `sv0-ef0` and 0 of
781 in `sv0-ef1`. The 2×2 therefore yields this measure in the two self-verification-on cells only, and any reading of
the four cells as a complete factorial on false passes would be reading two empty cells as zeros. What the two sv0 cells
do support is the execution-level outcome and the usable share, which the summary reports.

**Template B is section 13.** It passed its own gate at 15:59:53 on receipt
`9797f01d5ce3561fb7444112a9db6ed20ba8d16d055b2ab30d05c5f8a0bac4d6` and started at 15:59:59. The plan designates
template A as the primary measure, so B is the second condition of the same design and not a second chance at the target.

## 13 Template B: a verifier that never rejects

Template B finished at 18:46 after 166 minutes, exit 0: 11,760 steps, 2,735 skills. Its two self-verification cells come
out as:

| Cell | Confusion (tp/fp/fn/tn) | False pass / not usable | Rate | Task-clustered 95% BCa |
|---|---|---|---|---|
| `sv1-ef1` | 457 / 321 / 0 / 0 | 321 / 321 | 1.000 | [1.000, 1.000] |
| `sv1-ef0` | 395 / 193 / 0 / 0 | 193 / 193 | 1.000 | [1.000, 1.000] |

`fn` and `tn` are zero in both cells, which means the verifier passed every skill it saw: 1,366 verification replies,
every one of which begins with `PASS`. The miss rate is 0/852 and the agreement 852/1,366 = 0.624 — the agreement is
exactly the share of skills that happen to be usable, because the verifier's verdict carries no information.

**This is not something that changed today.** The archived template-B run in the same analysis file gives
76/76 = 1.000 and a miss rate of 0/674. On every record this project has, template B has never rejected a single
candidate. So the second template does not provide a second estimate of the false-pass rate: its 1.000 is a constant, and
the interval `[1.000, 1.000]` has zero width because every observation has the same value, not because the measurement is
precise. Reading that zero width as precision would be the one mistake this design most needs to avoid, so it is stated
here rather than left in a table. What template B measures is a verifier that cannot fail a candidate, and that is the
finding to report from it — not a false-pass rate.

**An internal check that the template only touches `sv1`.** The two `sv0` cells of A and B are identical row for row:
5,880 step records, matching on condition, trial, round, task id, execution outcome and code hash. That is what should
happen when the verifier is off, since the template is only the verification prompt, and it confirms the run compared
the two templates and nothing else.

**Correction on 13 December 2026.** Template A's pooled miss rate is 1,239/1,674 (0.740) and its false-pass
rate is 299/1,804 (0.166). The earlier comparison used 68/722 (0.094) and 70/130 (0.538) from the archived
Qwen 7B template-A control. Its description as the same model was wrong. The archived Llama 3.1 8B with
the matching model digest missed 1/673 and falsely passed 76/97. Differences in selection, tasks, calling
rules, sandbox and serving conditions prevent attributing the change to any one factor.
See the [task-level audit and separate archive rows](../audit-20261213/README.md).

The numbers above come from `Aijade.Experiments p2-models --run <template B>`, output at
`.research/runs/p2a-department-20261202/p2-models-templateB.json` (SHA-256
`4ce11ff72eb7cd3fc34074531b87638e2d8a98e4ddc429aac9b6421befe6bf3d`), extracted into
`experiments/p2-a/department-20261202/templateB-cell-diagnostics.json`.

## 14 The 4 November audit items on this run, and where the artifacts are

The plan's calling-rule and test-audit paragraph (added 4 November 2026) sets three items that bind a main run. Here is
where each stands on these two.

**(a) One calling rule in both prompts and the sandbox — satisfied by construction.** The bank's tasks carry a contract,
so the sandbox runs them in its public mode: the only thing it accepts is a top-level `solve` binding, and when that is
missing the verdict says so in as many words (`Sandbox.cs`, "the top-level solve binding is missing or not callable").
Both the generation and the verification prompt state the same rule, which is why the bank's contract text exists. The
consequence for the audit is worth stating: the archived bench's first re-scoring rule — calling a program through its
single top-level `const`/`let`-bound function because the sandbox's global-function search could not see lexical bindings
— has no counterpart on this run, because the public path never searches for anything but `solve`.

**(b) The author's reading of every test case against its statement — not done.** The bank's manifest says
`authorReview: PENDING` and the candidate review's own README says every author decision is pending. The run went ahead,
so its outputs were produced before the reading that the plan puts before any model output. Section 4, item 4. This
cannot be repaired afterwards and it is not a small thing: it is the check that would catch a test case the statement
does not determine, and the differential test below is precisely a measure of how much such cases would matter.

**(c) The differential test, and what is left of the reverse check.** The existing command could not run on this run at
all: it read the archived bench, keyed by ids like `arr-intersection`, and this run's ids are the bank's, so it returned
"0 candidates, 0 disagree" without an error — a silent zero, which is the failure mode this record keeps running into. The
check now takes its tasks and reference solutions from the caller, and `differential --public-bank <manifest>` reads both
from the bank under its manifest hash; the report records that hash and how many tasks were read. The command is otherwise
unchanged: the same perturbations, the same hidden-suite construction, the same rule that an input on which the reference
throws is dropped.

| | Tasks with a test-passing candidate | With a hidden suite | Hidden cases | Distinct test-passing candidates | Disagreeing with the reference | Tasks affected |
|---|---|---|---|---|---|---|
| Template A | 62 of 73 | 58 | 73,324 | 164 | 56 (34.1 %) | 21 |
| Template B | 63 of 73 | 59 | 81,153 | 80 | 30 (37.5 %) | 19 |

A candidate counted here passes the task's own cases and then disagrees with the reference on an input derived from those
cases by type-preserving perturbation. It is an upper bound on "passes the tests but is wrong", as the class comment says,
because a disagreement can also be a legal reading of a statement the reference itself only partly determines — and that is
exactly the case that item (b) would have settled and did not.

The reverse half of item (c), test-failing candidates against the statement, is not something I can complete. Its two
re-scoring rules in `oracle_audit.py` are written for the archived bench — its task ids, its `TEST_AUDIT`, its bench hash
— and one of them, the entry rule, cannot arise here by (a). The other, dropping one test case the statement does not
determine, is a reading of this bank's cases, which is the author review that is still pending. Inventing that reading
would be worse than reporting its absence. What can be given is the size of the job: 234 distinct test-failing source texts
in template A and 64 in template B. The December 13 task-aware recount finds 235 pairs in A because the same
source fails on both Mbpp/597 and Mbpp/805. Retain both tasks for the review.

**The artifacts, and why they are not in the repository.** Both runs are 176 MB together, almost all of it `calls.jsonl`
(121 MB for A), which holds every prompt and every reply. They are archived at
`.research/runs/p2a-department-20261202/main-run/template{A,B}/` and pinned here by hash so that a copy can be checked
against this record:

| File | Template A | Template B |
|---|---|---|
| `trials.jsonl` | `8ad4c562fe479fb1eeeb8a14fd20cd59a9046f6183cf1077fd24304e061b9184` | `20d0eee3d37eecfa2d3514267fc9536e774900c1a06a129df550224388a270b6` |
| `summary.json` | `501b96ce98b64fffe2100e2e4aef55d989162c6f2a1acdbed9501947b95277d2` | `91f6baa7dba7bf1c289b97c320a0668fa8f42401c2825034a754f4037da0c2d1` |
| `candidates.jsonl` | `782016ba80fc06fd208705bb967822aeaaa3a1a101b4b07da0986c3c44fc6315` | `4cbcfbd205c41929fba2d8c5eb215c16ace926b63ce7737e14131228f2364ba1` |
| `calls.jsonl` | `f70c1813f46b39c34f9fb4e1c5f11a2b0d7dfdfdc268443335198387974bbfe9` | `38d402ed9e070679f73de2e8a7c5bea7465530940c00863e6bb762f82aad0cca` |
| `differential.json` | `420020dd110c48398c52aafd2f11e788bbbfe75626315826cc2feb645b7a88a6` | `b1050abc20981b6e588e1bc7fd6793c74f11122bb13246b1e56b858c75f47170` |

## 15 Where the result is reported, and what the writing side still owes

The result is written into the dissertation at Section 5.10.1, and into the P2 drafts' §8.4 in both languages, in `docs`
commit `b000402`. It is not in 5.6: the findings there are measurements on the archived 44-task bench, and a rate from a
different task set has no place beside them. Every number in those passages is a `p2run.*` placeholder filled by
`_工具/facts.py`'s `p2a_main_run()` from the files of section 14, so none was typed into a manuscript.

Because the author's review of the ported cases is still `PENDING`, both passages report the result as one whose cases are
not independently human-reviewed, with the size of the differential disagreement beside it (56 of 164 test-passing
candidates in A, 30 of 80 in B). If the review is done later, those sentences are to be replaced with its date, scope and
dispositions, not deleted.

The rebuild has not been run. `facts.py` needs `os.O_NOFOLLOW` and the manifests pinned by sha256, which a Windows
checkout cannot reproduce, so `render.py` and the three builders still have to run on macOS with `AIJADE_NEXT` pointing at
this worktree.
