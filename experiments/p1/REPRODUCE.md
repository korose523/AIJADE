# Checking the promotion results

This package reconstructs counts from the public files at AIJADE revision `31d6b8680f2e0fe7673f1e6deb44961d59c96115`. It needs Python 3.10 or later and uses the standard library. Run the following commands at the repository or extracted archive root on an LF checkout. They require no network access, API token, database, language model, or renderer.

```sh
python3 -B -m unittest discover -s experiments/p1 -p 'test_*.py' -v
python3 -B experiments/p1/audit_alternative_designs.py --verify experiments/p1/alternative-designs-paired-readback.json
python3 -B experiments/p1/recount_promotion.py --check
```

The last command checks the SHA-256 digest of each of twelve inputs, recomputes the table and compares the result with `promotion-readback.json`. Omit `--check` to print the table. The new checker normalizes CRLF to LF before comparison. The older archive checker expects the original LF bytes.

## Reading the output

| Record | Recalculation | Interpretation |
| --- | --- | --- |
| Paired input cases | 7, 7, 7 and 8 detections out of the same 24. The first and fourth designs cover 11 inputs together. | The union describes complementary detections. No combined design was run. |
| Writes on detected trajectories | 1 for the first design and 9 for the fourth | These are event row increments across the entire trajectory, including setup. A written row may be valid. |
| Code faults C1–C5 | 1, 1, 5 and 0 | The consumer tests were authored after the faults were run. The same author constructed the faults and the tests. |
| Handwritten mutants | 9 of 18 implemented contract mutants, with 2 unimplemented. 13 of 20 gate mutants, or 13 of 15 after the original five reachability exclusions. | Reachability is an interpretation from the archive. The inclusive count remains visible. |
| Tool-generated gate mutants | The initial 66 kills became 70 after re-executing 13 cases individually. The denominator includes 326 uncovered mutants. | The main rate is 70/589. Restricting to executed mutants gives 70/263 and changes the question. |
| Survivor categories | 17 contract and 11 gate mutants labeled equivalent | These judgments were AI-assisted. Excluding them is a sensitivity calculation, pending independent review. |
| External renderer | Three repetitions of the same checks. Each contains 26 recorded checks, 6 replay cases and 17 adverse or recovery cases. | Each round has five records and four session identifiers because a restart uses its prior ID. I1 checks for duplicate writes and I2 checks completion after interruption. |
| End-to-end transcript | 18 distinct passing entries | This is a count of the archived checks. |

The program does not rerun the original experiments, validate semantic equivalence independently or estimate real-world fault prevalence. The four original P1-A, P1-B and P1-C plans under `experiments/plans/` record the design. The archive, when used, also contains `SHA256SUMS` for integrity checking with `shasum -a 256 -c SHA256SUMS` on macOS or `sha256sum -c SHA256SUMS` on Linux.
