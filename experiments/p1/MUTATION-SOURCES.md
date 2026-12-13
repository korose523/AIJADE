# P1-B source locations and file sensitivity

This check concerns Table 3. It uses the existing Stryker.NET results. It neither runs mutated code nor assigns semantic categories.

## Reproduce from a clone

Run in a full AIJADE clone with Python 3.9 or newer and Git. No model, database or .NET installation is needed. Use a repository with the archived objects available locally.

    python3 -B experiments/p1/check_mutation_spans.py
    python3 -B experiments/p1/test_mutation_spans.py -v

The historical run took place on [p1-b-run at 5cfcb12](https://github.com/korose523/AIJADE/commit/5cfcb1224a42d3330a76b94e3c9a3c7c5afde455). The [plan tree at 9922825](https://github.com/korose523/AIJADE/commit/992282542975dc6caa251432f6b77a4c0e1a521e) contains the same bytes for all nine files. The default path reads those nine pinned blobs from the plan because the run branch has separate history. If the run branch objects are also present, add `--run-tree` to the first command and compare the complete output. The tree at [31d6b86](https://github.com/korose523/AIJADE/tree/31d6b8680f2e0fe7673f1e6deb44961d59c96115/experiments/p1) supplies the outcome ledger and the original provisional survivor labels. Its newer PromotionService.cs cannot supply the source for that run. A shallow clone without the old objects cannot reproduce the source checks.

The offline kit uses the same files. From its root, run `python3 -B experiments/p1/check_mutation_spans.py --kit .` and the second command above. The nine plan blobs and two result records in the kit are checked against the same hashes as the clone.

## What can be checked

The published ledger identifies the run, mutation ID, file, start line and operator. It omits the columns and replacement text. A retrospective linkage used the five archived reports, the run record and the 175 single-mutant rerun records, each checked against its migration digest. Of 3,312 report entries, 1,944 belong to the nine source files selected in the original study. All five reports describe precisely the run-tree text for those files. Files outside the original population do not enter any score.

`mutation-spans.json` contains only the derived positions, literal replacements, source digests, changed-text digests, archive digests and revision identifiers. It omits local paths, raw test logs and test identifiers. Join each row by its full key to `independent-fault-set.json`. The byte hashes cover the original files. The locations are one-based with an exclusive end. The edited-text hash covers the complete UTF-8 text after substitution, excluding any leading byte-order mark. The check rejects unexpected coordinate conventions. Digest agreement demonstrates text identity. The derived file alone cannot establish how Stryker executed a test.

All 1,944 source edits yield distinct changed-file digests, which does not establish distinct program behavior or independent observations. Among the 28 provisionally equivalent survivors, five share their run, file, start line and operator with another mutation in the ledger. Four such groups occur. Precise spans and replacements distinguish those five. No label has been upgraded to a human judgment. A single-mutant rerun changes the recorded test status for 124 of 175 static survivors and leaves 51 surviving. The ledger field `hand` refers to test execution after applying a change individually.

## How much does any one file matter?

This is a retrospective descriptive calculation. For each matrix, subtract all mutations from one file, preserve the rerun rule, and recompute the ratio of total counts. Omitted files are never treated as random draws. The values below are proportions among executed mutations only.

| Matrix | All files | Smallest estimate after one omission | Largest estimate after one omission |
| --- | ---: | --- | --- |
| Contract drift | 406/570 (0.712) | 275/439 (0.626), omitting Events.cs | 336/429 (0.783), omitting V9EventService.cs |
| Promotion gate | 70/263 (0.266) | 60/247 (0.243), omitting Vse.cs | 54/191 (0.283), omitting PromotionService.cs |

Removing PgcGate.cs removes 107 of the gate matrix's 193 survivors and 38 of its 70 detections. The remaining score is 32/118 (0.271). The large number of survivors in this one file therefore does not account for the low pooled detection fraction by itself. These omission ranges describe the selected files. They are neither confidence intervals nor bounds on detection for promotion-changing faults.

`mutation-composition.json` also reports the score when uncovered mutations remain in the denominator. That calculation yields 406/833 (0.487) and 70/589 (0.119). The two matrices concern different files, operators and checks. A difference in raw score cannot identify a causal effect of choosing one matrix over the other.

The regression suite tests malformed locations, altered files, incorrect replacements, repeated keys, mismatched labels and changed outcomes. Its direct filters recompute all nine omissions independently of the counter subtraction in the main routine.
