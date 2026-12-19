# P2-A case reading by task-intent question (18 December 2026)

This folder publishes the material behind the case-reading counts reported for the P2-A public-task study
(the `p2run.cr.*` facts of the dissertation and of the skill self-assessment manuscript). It was released on
19 December 2026 with the first author's agreement. No program from the task bank, no reference solution and
no model candidate was executed to produce it, and no model was called.

## What it is

The 73 ported HumanEval+/MBPP+ tasks carry 20,276 test cases. Instead of ruling each case, the first author
ruled task-intent questions: places where the task statement the model saw does not fix the expected value.
An AI assistant (Claude) proposed the questions from the task statement, calling convention, original task
text and cases, and recommended keeping or deleting the cases of each question under default rules written
before any recommendation (`method-record.zh.md`, section 3). The first author confirmed those rules
unchanged on 19 December 2026, after the rulings. Further agents re-ran the rule scripts and checked the
indices; a later cross-task pass by the main session changed four recommendations and added one question
without a second check (method record, section 6). The planned spot check of the groupings was not recorded.

The first author ruled all 159 items (86 questions and the remaining cases of each of the 73 tasks) on
18 December 2026. Each case's outcome follows mechanically: a case is deleted if it belongs to any question
ruled "delete". Result: 2,740 of 20,276 cases deleted (28 of 318 original cases) in 25 tasks.

## Files

| Path | Content |
|---|---|
| `bank/p2a.json` | Frozen reading bank: task statements, calling conventions, original task text and all cases with their indices (derived from HumanEval+ v0.1.10 and MBPP+ v0.2.0; see the pins inside) |
| `questions/*.json` | One file per task: questions, affected case indices, options, recommendation and reasons, and the check log |
| `rules/*.py` | The rule script per task that derives each question's case indices from the bank (readable predicates, no hand-picked index lists) |
| `rulings/answers.jsonl` | The author's rulings, hash-chained; each entry records the hashes of the question file and bank it was made on |
| `export/20261218-164759/` | `case-index.json` (kept/deleted per case), `removed.jsonl`, `index-receipt.json` |
| `summarize.py`, `summary.out.json` | Recomputes every count from the files above and checks it against the export |
| `method-record.zh.md` | The method-change record (Chinese), written before any question list, recommendation or ruling, with later dated additions |
| `SHA256SUMS` | Hashes of every file in this folder |

## Check

```bash
python3 -I summarize.py bank/p2a.json questions rulings/answers.jsonl export/20261218-164759 out.json
cmp out.json summary.out.json
```

`summarize.py` verifies the hash chain of the rulings, that every ruling was made on the published question
file and bank, and that the recomputed kept/deleted cases equal the export. The rule scripts read only the
bank (`python3 -I rules/<task>.py bank/p2a.json`).

## Limits

The rulings were made after the run's results were known. The questions and recommendations come from an
AI assistant; the author did not read every case, and no spot check is recorded. Re-scoring the run with the
pruned cases has not been done; it requires its own prospective record.
