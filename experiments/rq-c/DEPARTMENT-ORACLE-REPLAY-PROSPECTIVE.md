# P2-R department groups: prospective record for the historical exploratory re-scoring (Node replay)

> **Status: confirmed by the author on 30 November 2026 at 13:17 KST; the Chinese record and this version are pushed.** Drafted by Claude on 26 November 2026 from the read-only checks on the Mac, revised on 27 November 2026 against the supervisor's review of that date, revised again on 30 November 2026 to fix the replay host, runtime and date, as the author decided that day, and corrected once more at 13:27:06 KST the same day, before the run, to quote the environment probe's measured `locale` (section 5, item 5) and to record the approval window's closing time. The replay starts only after this confirmation and push. The Chinese record is authoritative for wording; this file is its English counterpart and must be amended in step with it.

## 1 Basis

- The approved plan `P2-R_系服务器方案_20261118.md`: "the same historical exploratory re-scoring rule applies, reporting the original decisions and the re-scoring separately."
- The original plan `experiments/plans/2026-11-04-p2-r-regeneration.md` (`3f380be`), step 4: repeat the same re-tally on the regenerated records and report the two side by side.
- The supervisor's review of 21 November 2026: the department-server plan is approved; the experiment may be run first and what is run must be recorded and reported; the formal results belong in the GitHub repository the paper points to.
- The supervisor's review of 27 November 2026, section 1, point 1: (1) retrieve the three source commits, the second attempts' two approval receipts and private directory and the model-service logs left on the department computer, check them as section 8 of the 26 November check requires, and publish the three commits; (2) apply the planned exploratory re-scoring to both groups under a prospective record that the author confirms and pushes before it runs, reporting the result separately from the error rates computed on the recorded labels. When these two (and the account of deviations) are done, group A is adopted as P2-R's group A. Section 2, point 2: group B stays one exploratory cell.
- `P2-R_系服务器结果_Mac复核与更正_20261125.md`: this step had not been taken. `P2-R_系服务器结果_第二次复核与补充_20261126.md`, section 6: the re-scoring executes candidate programs; it is not a read-only analysis.
- Rule and procedure: `experiments/rq-c/DEPARTMENT-EXPLORATORY-ORACLE.md` in the code repository.

## 2 What is and is not done

Done:

- One Node replay per group, for the second attempts' regeneration of group A (Ollama 0.40.0) and group B (0.40.16). Within each subgroup (`second-family`, `template-a`, `template-b`), every distinct (task, code) pair is executed once under each of three label sets: `asRun`, `entry`, `entryAndTest`.
- After the replay, read-only capture, transcription and scoring (`capture`, `produce`, `score`).

Not done:

- No model is called and no regeneration is rerun.
- The sandbox, the harness and the rule are not changed. The only excluded case remains `str-to-camel`'s `["Hello-World"]`; none is added.
- A and B are not pooled, and their results are not summed.
- The re-scoring is not combined with, and does not replace, the error rates computed on the recorded labels.
- Until the retrieval and check of section 1, this re-scoring and the account of deviations (Section 5.10.3 and Appendix B) are all done, no number from either group enters Chapter 5 or P2, whether computed on recorded labels or re-scored. What happens afterwards is in section 9.

## 3 Nature and deviations

- Exploratory analysis. The rule was fixed on 4 November 2026; the replay procedure was committed on 19 November 2026 and validated on synthetic cases. Neither has changed since; the hashes are in section 4.
- A plan is not a preregistration. The author and Claude had seen both groups' statistics on recorded labels when this record was written, and the supervisor's review when it was revised on 27 November 2026.
- Date: the author fixed the replay for 30 November 2026, the same day. The plan puts new stages on 2 December 2026 and later, so this is a date deviation; following the supervisor's "go ahead and run it" of 21 November and the decision of 27 November not to pursue the early start of 24 November, it is recorded in the list of deviations and not treated as an open question. The results go to the supervisor at the meeting in the first week of December.
- Host and runtime deviation: this record was written pinning the Mac's `/usr/local/bin/node` v24.22.1. On 30 November 2026 the author fixed the replay host as the department computer used on 24 November, under its WSL 2 Ubuntu, with `/usr/bin/node` v22.22.1 (`d0efb6fc…`). Stop rule 3 forbids changing the time zone, the Node version or the evaluator in order to pass; this change was fixed before the run and is recorded as a deviation, and if the scorer later refuses because the baseline disagrees, the runtime must not be changed a second time to get past it. The host name appears only in the private approval record, never in this file.
- Correction of the environment probe reading (before the run, 30 November 2026 at 13:27:06 KST, with the author's agreement): section 5, item 5 originally quoted `locale` as `"C"`, because `probe-node.sh` read `process.env.LC_ALL`. The launcher compares the `locale` Node resolves through ICU, which under the same minimal environment is `"en-US"`. Had `"C"` been carried into the approval record, the launcher would have refused one step before execution with `Node environment differs from approval` and spent the single start that stop rule 2 allows for the group. The quotation was corrected to the measured value before the run. The Node version, the time zone, the evaluator and the rule were not changed; this is a correction of the record's own text, not of the run's conditions.
- Group B is exploratory by the supervisor's decision of 27 November 2026: reported as one exploratory cell, never pooled with or added to A, never in a conclusion sentence, never in P2.
- The source commits used for the regeneration, `9f67b1b`, `204af3a` and `fddf9a1`, were not public when this record was written. They were retrieved, checked and published on 30 November 2026 (merge `9908fa6`; record `P2-R_现场取回与核对_20261130.md`). The supervisor's point 1 puts retrieval, check and publication first and the re-scoring second, so this record replays only after them (section 5, item 2).
- The prospective record of 23 November 2026 described the re-scoring as a read-only step back on the Mac. That was inaccurate: the replay executes candidate programs. This record governs.

## 4 Inputs and hashes

| Item | Group A | Group B |
|---|---|---|
| Archive | `P2R-A-20261124T050529Z.tar.gz` `6f7d000c68ef2f79f449e84962cab527391a5c3c93e07a84a096aeec85b610fd` | `P2R-B-20261124T072236Z.tar.gz` `4b85864bce3998a32030b111a10ab5c333f42b87a5b3f463494ce1e56c67c103` |
| Regeneration phase receipt `phase-result.json` | `ee47eff950f4089034ea4b277dcf0120284c737eae6e26ad324dfaca55ac0a8d` | `8c76e54e6f2e86fa4b7000e0e82fb1965fb84dcb46d1e087d11609abc3069c64` |
| Regeneration finished (UTC) | 2026-11-24 07:21:29 | 2026-11-24 09:23:47 |
| Regeneration approval receipt (retrieved 30 November 2026) | `f40dac11b3a8af6279115f9a63255620802d6631786dac81dc31f2cd2e07e1ec` | `6590d806659e39f0e3c15725663e717fb3f431a21b3a79bb8d355439ec9ee6d9` |
| Replay manifest (generated at `ddce901` under Python 3.9.6) | `867c4168e1db6c02b4ed9b7bf144aea1298d4969443f49f961e05c25eeeaccd4` | `cc33cd9407071d56ea0df26ace7513a85af37cbbba1d974e28bb1a8a560e6956` |
| Programs in the manifest (three subgroups) | 69 / 56 / 52, 177 in all | 65 / 57 / 54, 176 in all |
| Label-set executions; case-call cap | 531; 2,718 | 528; 2,718 |

Shared by both groups:

| Item | SHA-256 or identifier |
|---|---|
| worklist | `04bf4f7f96b41b888ce22f81de4bf533b3d3edc53d38a0f3f6828785b898b91d` |
| Source commit the receipt records (the launcher checks it; the runner DLL predates the three on-site commits); runner DLL | `fddf9a1b860d9c27b5360258bdcbf346efe904a3`; `a0048ccf13dc11a93d4cd9a98cc6a66b214f44b8835cd578829775e3cb7e3aac` |
| Rule contract | `5bf1e6c6b21910e25ca6ac6f1f40d1cda0ed942b3f0775874f566c47379a7589` |
| `oracle_audit.py`; the Node evaluator text inside it | `d790d9ddaa8a7425d0b8bc945e97007dce8c96d94444be47ab0fbda08275a349`; `f30dc04f35c8c0590a764b07c526c5bc080629d7923bcc50f0f80a087423a3c1` |
| Instrumented evaluator `evaluator.bin` | `3c483ed069de54a4ef5591aeea45c00a22090dedd2d3080585a76316aab96b03` |
| Harness `bench-data.json` (44 tasks, 228 cases) | `2a2873e44499418a9cb6031862547ea70bf1722128e0ba6d10a6ad3f38aa85d6` |
| Retained historical audit `oracle-audit.json` | `615f08d8fc849c3acfbbf7c6662efc5a08e3733d074032de2c8282315e9fffae` |
| Archive self-check output (Python 3.9.6) | `9a0ffc8ca869758d3e754b40ad2c27744073874f9fc48cd1e983f798aa3cf24d` |
| `rescore_department_oracle.py`; `launch_department_oracle_replay.py` | `3e22e6c0e6b998b6d79e3cd058cd1ea282490a8ff3f57e3fe3adfea1f3e75e68`; `e0573358e3074b4cb66f7e3f271a4a241bfb90f3445d0b58294430a564e9611b` |
| Supervisor's review of 21 November 2026 (PDF); the plan PDF the supervisor read | `527b39aaf98741a982a0532e831d84d52a125e1ed8634b756290d1970d9020fa`; `d0d451cc2c76f915733c0c41e5b5ece7ccea40ecc7a59191fd97bac7e94f841c` |
| Supervisor's review of 27 November 2026 (PDF; the launcher does not check this file) | `405890cad697f28c9d20c52cbe424949cea4ac590191ab3839b85a3102090c26` |

## 5 Preconditions

1. The second attempts' two approval receipts are retrieved and their SHA-256 equals the values above. The launcher checks the originals against the phase receipts; without them it does not start. **Met on 30 November 2026.**
2. Section 1, point 1 (1) is done: the three source commits are checked for source differences as section 8 of the 26 November check requires (including its section 2, item 7, whether the uncommitted `Program.cs` in the working copy is byte-identical to the file in `fddf9a1`), and published; the second attempts' private directory and the model-service logs are retrieved; the check is written up as a dated record. If any item cannot be retrieved, does not match or cannot be published as it stands, it is recorded as it is and reported to the supervisor, who decides whether the replay still runs. **Met on 30 November 2026** (`P2-R_现场取回与核对_20261130.md`).
3. The checkout used for the replay is clean; its commit is the one that carries the last pre-run version of this record (`457a452` adds this file, `e2ed638` fixes section 5.3, and the pre-run correction is its own commit), and that commit's hash is written in the Chinese record and in the approval record's `sourceCommit`.
4. Replay host: the department computer, under WSL 2 Ubuntu, as the author fixed on 30 November 2026. Node: `/usr/bin/node`, SHA-256 `d0efb6fcb9d023ba4e2b160ec2384dc28fe4f17732141ef47f676828fa960505`, v22.22.1. The host name is written only in the private approval record.
5. The Node environment is probed by the author under `LC_ALL=C`, `LANG=C`, `TZ=UTC` and written into the approval record; the launcher pins the evaluator to that environment. The probe of 30 November 2026 returned `{"runtime":"node","runtimeVersion":"v22.22.1","platform":"linux","architecture":"x64","osRelease":"6.18.58.1-microsoft-standard-WSL2","locale":"en-US","timeZone":"UTC"}` (`locale` corrected to the measured value at 13:27:06 KST before the run; see section 3); the command and its output are kept in the project's `.research/runs/p2r-department-20261124/rescore-20261130/`.
6. One replay approval record per group, filled in and hash-checked by the author, not by a script; the wrapper and continuation scripts must not skip this step (supervisor's review of 27 November 2026, section 1, point 2). The approval time is the moment the author approved; any statement in the record about the author's approval is written only after that approval. Window: 2026-11-30 13:18 KST to 15:00 KST, both fixed by the author that day.
7. This record is confirmed by the author (30 November 2026, 13:17 KST) and both the Chinese record and this version are pushed (the push commits are written at the end of the Chinese record).

## 6 Steps

1. `manifest`: one per group; the SHA-256 must equal section 4, otherwise stop.
2. `plan`: a new session identifier per group.
3. `run`: A first, then B, each in a new private directory.
4. The author checks the thirteen files and writes the review record.
5. `capture`, `produce`, `score`.

## 7 Expectations written in advance

A static screen of the rule's text was made; no program was executed. `entry` can only change the decision of a program the sandbox found no callable function for and that has a top-level `const` or `let` binding; `entryAndTest` can additionally change only `str-to-camel` programs. Programs outside the subgroup's archive: 29 in group A, 14 of them with a recorded failure; 35 in group B, 15 with one. Among those with a recorded failure, only one has a top-level `const` or `let` binding — `math-round-to` in group A's `second-family` (code digest `23ffb1407f2d…`), which appears only in cells without self-assessment and also has a `function solve`; `str-to-camel` has none.

Expectation: the replay changes no new program's decision; the only programs whose decision changes are those byte-identical to the archive and already changed in the historical audit. This is an expectation to be tested by the replay, not a result.

## 8 Stop rules

1. If `manifest` or `plan` refuses (hash mismatch): stop; no approval record is written.
2. One start per group. If the launcher returns `REPLAY_PROCESS_EVIDENCE_REFUSED` (non-zero exit, timeout, interruption, Node environment differing from the approval, events disagreeing with standard output), keep the directory and the receipt and do not retry in the same directory or session. A retry requires a supplementary record, pushed, and a new session and directory. A failed attempt is reported as it is.
3. If the scorer refuses because "the baseline replay disagrees with the recorded labels on self-assessed skills", that group stops without a re-scoring table and the programs and tasks involved are reported. The time zone, the Node version and the evaluator are not changed to get past it.
4. Disagreement on skills without self-assessment is counted and reported.
5. Control: on programs shared with the archive, the replay's three label sets must agree with the historical audit (the same members in the `entry` class and in the `test` class). Disagreement is reported as it is and that group's re-scoring table is left unexplained for the time being.
6. One group stopping does not affect the other. The two are not pooled.
7. Nothing starts outside the approved window.
8. If a group stops under items 1, 2 or 3 it has no re-scoring result and that is reported as it is. In that case, or on disagreement with the historical audit under item 5, whether group A's numbers may still enter Chapter 5 and P2 is reported to the supervisor, who decides; neither the author nor Claude presumes it.

## 9 What is reported

- One exploratory table per group and subgroup: `asRun` (the recorded execution, which must agree with the original decision) beside the two re-scorings (`entry`, `entryAndTest`), with confusion counts, false-admission and false-rejection rates and their denominators, task-clustered intervals, and the number of distinct candidates.
- Every program whose decision changed, listed with task, code digest, whether it is byte-identical to the archive, and its class in the historical audit.
- Outcome counts per label set (pass, case failure, no callable function, setup error, timeout) and the failing case indices of new programs.
- The number of baseline disagreements, split into skills with and without self-assessment.
- The archive's three tables as the control.
- Process facts: Node version and hash, session, exit codes, the hashes of the thirteen files, deviations.
- Reading by program and by task, not by pooled totals.
- Separate from the error rates on recorded labels: the tables computed on recorded labels in Chapter 5 and P2 (the three rates with BCa intervals, archive and group A side by side) are not altered by the re-scoring; the re-scoring is its own table and its own paragraph, an exploratory result, not combined into one estimate.
- Group A: only when the retrieval and check of section 1, this re-scoring and the account of deviations are all done do group A's numbers on recorded labels enter Chapter 5 and P2; group A's re-scoring is reported separately as exploratory.
- Group B: the re-scoring result goes into the result record. In the dissertation group B stays one exploratory cell and is not put in P2. Whether that cell mentions group B's re-scoring: **[author and supervisor]**.
- Each group is reported on its own; nothing is pooled or summed, including where the several comparisons involving both groups overlap.

## 10 What may not be claimed

- That the re-scoring is the corrected result. It only relabels a recorded path; rerunning under the corrected rule would take another path through the loop.
- That the re-scoring replaces the recorded labels. The run's own labels remain the reported estimate.
- That the comparison of test cases with the task statement was independently verified by a human. It is an AI-assisted reading.
- That the re-scoring tests or corrects the "first call" difference described in section 4 of the 26 November check. The re-scoring keeps the recorded self-assessment decisions and only relabels executions; it does not touch self-assessment replies.
- That the re-scoring may be combined with the error rates on recorded labels into one estimate, or that the two groups' re-scorings may be pooled.

Author confirmation: I confirm this prospective record (2026-11-30 13:17 KST)  Date: 2026-11-30
