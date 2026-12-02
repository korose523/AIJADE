# Stage 3: the precision design, recommended

**Status.** A recommendation, not a decision. The plan (`P2-A_candidate-diversity.md`, stage 3) leaves four fields to the
author and the supervisor: the development/selection split, the interval type, the target half-width and q. This note gives
each a value, the arithmetic behind it, and what the arithmetic says about the target. Nothing here is registered until the
author and the supervisor agree.

## 1 What stage 2 fixed

422 tasks, 1266 candidates, `llama3.1:8b` at commit `342ff6e`. Usable share at temperature 0 is 200/422 = 0.474; 146 tasks
are usable at every temperature, 187 at none, and 89 are neither.

Stage 4 keeps only the tasks that are neither, so **the selection pool is 89 tasks before the development split**, not the
425 that stage 0 classed as direct and not the ~340 the plan assumed. This is the binding constraint on everything below.

## 2 The four fields

| Field | Recommended | Why |
|---|---|---|
| Development/selection split | master seed 42, development share 20% | both are values the plan already carries; 42 is the seed the whole design uses, and 20% is the plan's own example. Choosing them after seeing stage 2 is a deviation, and it is disclosed: because neither value was picked by looking at the outcome, the split is not selected on the result |
| Interval | BCa | the paper's estimand for these rates uses the task-cluster bootstrap with BCa; the plan quotes both, and the 0.421 half-width that sets the target is the BCa one |
| Target half-width | 0.15, kept | the plan's target; keeping it is what lets the result be read against the prespecified sentence |
| q | 8 | the plan's example, and the existing bench's mean exposure is 8.2 slots per task |

## 3 The arithmetic

**M, the tasks with an unusable skill the target needs.** The existing bench gives 5 such tasks and a BCa half-width of
0.421. Width scales as one over the square root of the number of tasks carrying the event, so 0.15 needs
(0.421 / 0.15)² = 7.9 times as many: **M ≈ 39**.

**p, the share of selected tasks that yield one.** The plan's planning value was 5/44 = 0.114 from the existing bench, which
was not selected for difficulty. After stage 4 the selected set is selected for exactly this, so p has to be measured on the
pilot: of the 89 mixed tasks, 35 have an unusable candidate at temperature 0, the temperature the main run decodes at.
**p = 0.393.**

**N.** N = ⌈M / p⌉ = ⌈39 / 0.393⌉ = **100 tasks**. After a 20% development split the pool holds 338 of the 422, of which
**73** are neither all-usable nor all-unusable, so the plan's rule applies: N cannot exceed what the rule keeps, N takes that
number, and the half-width expected there is reported with the design. `select` computes it exactly rather than by estimate:
seed 42, 20% share, q = 8 gives **N = 73**, 26 of them carrying an unusable first candidate, **T = 49**.

**q and T.** T is the smallest value with ⌊12T / N⌋ ≥ q. With N = 73 and q = 8, 12T ≥ 584, so **T = 49**, which is 8.05
slots per task per round.

**Calls.** At the plan's measured 0.35 calls per slot, one template needs 0.35 × 240 × 49 ≈ **4,100 calls**; both templates
about 8,200. At the 1 to 3 seconds per call this machine showed in stages 1 and 2, that is one working day.

### What the three plausible splits give

`select` was run for three development shares, all at seed 42 and q = 8. The tool is in the repository; the numbers are what
it printed, not estimates.

| Development share | Pool | N | Carrying an unusable first candidate | p | T | Expected half-width | Meets 0.15 |
|---|---|---|---|---|---|---|---|
| 20% (the plan's example) | 338 | 73 | 26 | 0.356 | 49 | 0.185 | no |
| 10% | 380 | 81 | 29 | 0.358 | 54 | 0.175 | no |
| 0% | 422 | 89 | 35 | 0.393 | 60 | 0.159 | no |

## 4 What the arithmetic says about the target

**The 0.15 target is not reachable on this frame with this model**, and not because of the split: with no development share
at all the pool is the full 89 mixed tasks, 35 carrying the event, and the expected half-width is 0.159 — still above 0.15.
Reaching 0.15 at p = 0.356 would need 110 selected tasks; the rule leaves 73. The limit is the 187 tasks the model cannot
solve at any temperature and the 146 it solves at every one; the rule keeps neither, and what is left cannot carry a 0.15
interval.

So the recommendation is to run to the plan's **"target missed"** branch and say so in the prespecified words, reporting
N = 73, the observed interval and its half-width. Two alternatives exist and both cost more than they return:

- **Widen the frame.** The bank already holds both HumanEval+ (116) and MBPP+ (306); the shortfall is model difficulty, not
  frame coverage. A bigger frame would mean porting more benchmarks, which the plan requires permission for and which would
  change the task population after stage 2 measured it.
- **Drop the development share.** It buys 0.159 instead of 0.185 and costs the plan's guarantee that no task whose candidate
  shaped the design enters an estimate. The recommendation keeps the guarantee.

## 5 What this does not decide

The main run still needs a second gate receipt within 15 minutes of its start, and the approval record's hashes. The two
templates are separate runs with separate receipts. P2-B follows and reuses this task set, so its own numbers wait on N.
