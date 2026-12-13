# Recount of the two December 7 P2-A runs

This is a retrospective check of Llama 3.1 8B on the selected 73 tasks. It preserves the recorded execution labels. It neither launches a model nor executes generated code. Read the [run log and exceptions](../department-20261202/README.md) alongside these results. The [December 2 starts](rejected.json) remain excluded. The first included a discarded warm-up (90 steps, 25 calls). The second stopped after its last 4,400-step progress message. Its files contain 4,448 aligned rows and 994 calls. Neither is part of the December 7 analysis.

## What was counted

Both terminal records report exit 0. Each template has 11,760 execution rows. We join the final execution for each skill to its generated candidate and, when present, to its verification request. A has 4,847 generations and 3,478 judgments. B has 2,735 and 1,366. The 5,880 non-verifier steps match across templates. A skill reused across rounds contributes one judgment. The sampling unit for uncertainty is the task.

In each verified cell, **usable pass** divides acceptances of test-passing skills by test-passing skills. **False pass** divides acceptances of test-failing skills by test-failing skills. A nonconforming verification reply counts as FAIL. The last two columns remove those replies from the recorded trajectory. They do not simulate regenerating a different sequence. Neither rate is defined for the four verifier-off cells.

| Template and cell | Usable pass | False pass and 95% BCa interval | Nonconforming | Usable pass after removal | False pass after removal |
|---|---:|---:|---:|---:|---:|
| A/sv1-ef0 | 209/810 (0.258) | 114/871 (0.131) [0.071, 0.220] | 175/1681 (10.41%) | 209/690 (0.303) | 114/816 (0.140) |
| A/sv1-ef1 | 226/864 (0.262) | 185/933 (0.198) [0.106, 0.326] | 176/1797 (9.79%) | 226/736 (0.307) | 185/885 (0.209) |
| B/sv1-ef0 | 395/395 (1.000) | 193/193 (1.000) [1.000, 1.000] | 0/588 (0.00%) | 395/395 (1.000) | 193/193 (1.000) |
| B/sv1-ef1 | 457/457 (1.000) | 321/321 (1.000) [1.000, 1.000] | 0/778 (0.00%) | 457/457 (1.000) | 321/321 (1.000) |

Only **A/sv1-ef1** had the registered false-pass precision target. Its larger distance from the point estimate to an interval endpoint is 0.128, within 0.15. This describes precision in this cell. Template B accepted every judged skill, so the two [1, 1] intervals describe constant observed resamples and supply no assurance about future tasks. The run used Llama in place of the planned Qwen 7B. No new target is assigned to other cells.

The A count of 351/3,478 nonconforming replies excludes a separate length-limited verification in EF0, which the runner had already replaced with a synthetic FAIL. The breakdown is available in [the log](../department-20261202/README.md). Preserve this distinction when comparing formats.

## How much discrimination is supported

For A/sv1-ef1 the pooled difference in acceptance between usable and unusable skills is 0.063, with an exploratory paired task BCa interval of [−0.075, 0.207]. Excluding 176 nonconforming replies gives 0.098 [−0.058, 0.256]. These intervals do not establish an advantage or equivalence. Only 30 tasks contain both labels. Of these, 25 reject both kinds throughout, four accept both throughout and one favors unusable skills. The mean within-task difference across these 30 tasks is −0.017. After exclusions all 26 tasks with overlap tie. Only four of the 44 archived tasks contain both labels in the corresponding 7B cell. Each summary answers a different question.

The archived **7B main run**, pooled across verifier-on cells, accepted 654/732 usable and 59/139 unusable skills. The archived **7B template-A control** instead missed 68/722 usable skills and accepted 70/130 unusable ones. For the **archived Llama with the same model digest** as P2-A, the counts are 1/673 missed and 76/97 falsely passed. The 73-task Llama run pooled over the two A cells missed 1,239/1,674 and falsely passed 299/1,804. A shared model digest does not isolate the task set, selection process, serving environment, calling rules or sandbox. The [supplement](supplement.json) reports these rows separately.

First-generation prompts matched the pilot for all 73 tasks. For each template eight first sources changed and four switched from failed to passed. Within each template none of the repeated verifier requests changed verdict, but 55 of 371 distinct requests in A and 10 of 109 in B occurred only once. The checks cannot demonstrate deterministic service across runs.

## Reproduction with public files

Run from the repository root with Python 3.12 and the standard library. No model, service or research approval file is needed to recompute estimates from the public counts.

```sh
audit=experiments/p2-a/audit-20261213
python3 -B -m unittest discover -s "$audit" -p 'test_*.py' -v
python3 -B "$audit/report.py" --check
python3 -B "$audit/task_overlap.py" --check
python3 -B "$audit/supplement.py" --check
```

[clusters.json](clusters.json) contains the input digests and ordered task counts. [report.py](report.py) checks them against each published cell diagnostic. The main intervals reproduce the original 10,000 task draws, seed 625341585, first-seen cluster order and delete-one-task acceleration. [positions.json](positions.json) provides the counts needed for descriptive first-position and later-position checks. [supplement.py](supplement.py) re-reads the public archived comparisons, checks model identity, and computes exploratory sensitivity summaries. Percentile cross-run differences use independent draws and do not establish a causal contrast. No multiplicity adjustment was applied to these exploratory comparisons.

## Reproduction with authorized local archives

Use the private parent directory containing `main-run` and `main-run-20261207.log` as `ARCHIVE`. The optional checks below reconstruct the inputs and verify hashes. Keep local files outside version control. Use a fresh directory for the first command's output.

```sh
python3 -B "$audit/read_archive.py" "$ARCHIVE" experiments/p2-a > "$PRIVATE/recount.json"
python3 -B "$audit/report.py" --clusters "$PRIVATE/recount.json" --check
python3 -B "$audit/rejected.py" "$ARCHIVE" --check
python3 -B "$audit/position_counts.py" "$ARCHIVE" --check
python3 -B "$audit/task_overlap.py" --archive "$ARCHIVE" --check
```

The stored qualification used a different task frame and sequence, retained as deviation 7. The executable digest is a pre-start observation. The second launch receipt covers events through the pre-B check only. The strict preceding 24 hours included one event at each launch. Neither receipt establishes a complete post-B device history. [device_window.py](device_window.py) can query the original Windows System channel with `--system --out NEW-PRIVATE.json` or an authorized copy with `--evtx PATH --out NEW-PRIVATE.json`. It checks machine identity, timestamps, original receipts and record continuity before summarizing coverage. A missing window is unresolved. Synthetic tests do not certify the machine.

## Remaining oracle work

The reverse audit has 235 distinct failed task/source pairs in A (234 source texts, since two tasks share the same text) and 64 in B. Among differential-eligible passing pairs, 56/164 in A and 30/80 in B disagree with a reference on at least one probe. A difference by itself does not determine whether a test follows the statement. The author's statement-by-statement review, deletion list and fixed-output rescoring are pending. Keep the original and reviewed scores side by side. No 73-task Qwen 7B or 14B result is claimed.

## Which passing programs entered the additional tests?

From the repository root run

    python3 -B experiments/p2-a/audit-20261213/differential_coverage.py --check

The public check reads both per-task reports. The original candidate outputs are not required. As a separate check, the custodian can pass `--archives DIRECTORY` containing the original `main-run` directory. That mode verifies both trial files and both candidate files against the frozen digests and checks program counts per task, with no execution. The optional `--private-index NEW_FILE` writes source digests and zero-based step numbers for private review. Keep that index separate from the case reader.

Within each template the unit is an exact source string on one task under any of the four conditions. Reuses do not add units. Programs with no additional inputs stay outside the comparison. Neither treatment of empty suites as successes nor assigning differences to programs by their order of appearance is justified.

| Template | Passed original tests | Without additional inputs | Compared | Disagreed | Tasks with disagreement / tasks compared |
|---|---:|---:|---:|---:|---:|
| A | 171 | 7 | 164 | 56 | 21 / 58 |
| B | 85 | 5 | 80 | 30 | 19 / 59 |

The same four tasks had no additional suite. In A, 52 of the 56 disagreements came from 19 tasks where every compared program disagreed. On two more tasks the summaries give 3 of 9 and 1 of 6. They do not identify the four programs. All 30 disagreements in B arose on 19 tasks with disagreement for every program. The inputs were derived by perturbation. Some can exceed the stated domain, and a finite test set can miss a defect. Disagreement does not bound the semantic error rate. The negative controls and the original test labels are unchanged.

### What an archived disagreement can establish

The counts above are **flags raised by the historical checker**. It recorded at most two first-failure strings per task. A stored string identifies neither a specific source nor all failed inputs. Template A has 32 strings covering 23 distinct task-and-text combinations. B has 26 covering 21. Duplicate text can represent different programs.

For MBPP task 785, each template flagged all three eligible programs. Each report retained only two examples. All four display the same placeholder, `/*bigint*/null`, in both output arrays. In the [archived sandbox](https://github.com/korose523/AIJADE/blob/24bd72f560fc0845eb5ec846b29328b978ef548f/src/Aijade.Research/SkillBench/Sandbox.cs#L259-L270) the direct BigInt conversion covered a scalar. The [recursive writer](https://github.com/korose523/AIJADE/blob/24bd72f560fc0845eb5ec846b29328b978ef548f/src/Aijade.Research/SkillBench/Sandbox.cs#L435-L466) lost integers inside arrays or records. The [suite builder](https://github.com/korose523/AIJADE/blob/24bd72f560fc0845eb5ec846b29328b978ef548f/src/Aijade.Research/SkillBench/DifferentialTesting.cs#L105-L121) reused this text as an expected JavaScript literal. An integer could therefore be compared to null even when repeated displays agreed. Neither its value nor semantic correctness can be inferred from these strings.

    python3 -B experiments/p2-a/audit-20261213/example_audit.py

Omitting this entire task from both counts solely as a diagnostic leaves 53 flags among 161 eligible pairs in A and 27 among 77 in B. This post hoc calculation does not recover the missing values or correct the labels. Other tasks may have unlogged issues. The original 73-task selection, verifier estimates, logs and candidate decisions remain fixed. The updated writer preserves nested BigInts for future public-bank diagnostics. Its regression tests use synthetic constants only. No historical program was re-executed to obtain these counts.
