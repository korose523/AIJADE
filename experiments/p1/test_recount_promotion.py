"""Direct, negative and denominator checks over the original P1 archive."""
import json
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from recount_promotion import (
    ROOT, KEYS, INPUT_FILE, sources, hand, recount, rendering, tool_scores
)


class RecountTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = sources(ROOT)
        cls.table = recount(cls.raw)

    def test_matches_file_and_original_cases(self):
        self.assertEqual(json.loads((ROOT/'promotion-readback.json').read_bytes()), self.table)
        p = self.table['paired']
        self.assertEqual((24, 8, 11, 13), (p['inputFaults'], len(p['classes']), p['strictOrAudit'], len(p['missedByAll'])))
        self.assertEqual([7, 7, 7, 8], [p['detections'][k] for k in KEYS])
        self.assertEqual([1, 1, 1, 9], [p['detectedEventRowDeltas'][k] for k in KEYS])
        self.assertEqual([[0, 24]]*4, [p['validInputFlagsAndTotals'][k] for k in KEYS])
        self.assertEqual([1, 1, 5, 0], [len(p['meaningFaultsCaught'][k]) for k in KEYS])
        self.assertEqual(['C1','C2','C3','C4','C5'], p['meaningFaultsCaught'][KEYS[2]])

    def test_mutation_datasets_stay_separate(self):
        c, g = self.table['contract'], self.table['gate']
        self.assertEqual((287, 9, 18, 2), (c['assertions'], c['caught'], c['implemented'], len(c['excludedUnimplemented'])))
        self.assertEqual((13, 20, 15, 5), (g['caught'], g['implemented'], g['afterExclusion'], len(g['excludedAsUnreachable'])))
        d, t = (self.table['mutationTool'][k] for k in ('drift','gate'))
        self.assertEqual((286,406,833), (d['rawKilled'],d['killed'],d['scoreDenominator']))
        self.assertEqual((66,13,70,589,326,263),
                         tuple(t[k] for k in ('rawKilled','individuallyReexecuted','killed','scoreDenominator',
                                             'notCovered','executedOnlyDenominator')))
        self.assertAlmostEqual(70/263, t['executedOnlyScore'], places=6)
        self.assertEqual((17,11), tuple(x['aiAssistedSurvivorLabels']['equivalent'] for x in (d,t)))

    def test_interrupted_runs_are_session_records(self):
        self.assertEqual(18, len(self.table['endToEnd']))
        self.assertEqual(3, len(self.table['renderer']))
        for r in self.table['renderer']:
            self.assertEqual((5, 4, 55, 11, 44), tuple(r[k] for k in (
                'sessionRecords','distinctSessionIds','registered','receipts','unknown')))
            self.assertEqual(([26,26],[6,6],[17,17]),
                             (r['recordedChecks'],r['replayAgreements'],r['adverseAgreements']))

    def test_digest_is_checked_before_processing(self):
        with TemporaryDirectory(dir=ROOT) as td:
            (Path(td)/INPUT_FILE).write_bytes(b'{}')
            with self.assertRaisesRegex(ValueError, 'source digest'):
                sources(Path(td))

    def test_reversed_signal(self):
        data = deepcopy(self.raw[INPUT_FILE])
        row = data['rows'][0]
        row['detected'] = not row['detected']
        with self.assertRaises(ValueError):
            recount({**self.raw, INPUT_FILE: data})

    def test_counter_is_not_a_flag(self):
        for flag in (False, 0.0):
            data = deepcopy(self.raw['mutation/mutation-report.json'])
            data['baseline']['failures'] = flag
            with self.assertRaises(ValueError):
                hand(data)

    def test_cannot_exclude_detected_case(self):
        d = self.raw['gate-mutation/mutation-report.json']
        caught = next(r['id'] for r in d['mutants'] if r['observedVerdict']=='caught')
        with self.assertRaises(ValueError):
            hand(d, {caught})

    def test_mutant_identity_and_followup(self):
        for op in ('duplicate','missing','bad_static','invented_rerun'):
            with self.subTest(op=op):
                data = deepcopy(self.raw['independent-fault-set.json'])
                rows = data['mutants']
                if op=='duplicate':
                    rows[1][0] = rows[0][0]
                elif op=='missing':
                    rows.pop()
                elif op=='bad_static':
                    rows[0][4] = 1
                else:
                    next(row for row in rows if row[5]=='NoCoverage')[6] = 'Killed'
                with self.assertRaises(ValueError):
                    tool_scores(data, self.raw['survivor-reading.json'])

    def test_only_actual_survivors_can_be_labeled(self):
        for field, value in [('key','gate-unknown'),('category','irrelevant'),('matrix','other')]:
            with self.subTest(field=field):
                data = deepcopy(self.raw['survivor-reading.json'])
                data['rows'][0][field] = value
                with self.assertRaises(ValueError):
                    tool_scores(self.raw['independent-fault-set.json'], data)

    def test_missing_pass_but_totals_unchanged(self):
        data = self.raw['e2e-main.txt'].replace('PASS', 'MISSING', 1)
        with self.assertRaises(ValueError):
            recount({**self.raw, 'e2e-main.txt':data})

    def test_recovery_requires_event_conservation(self):
        for prefix, key in [('I1','eventsAfterSecond'), ('I2','eventsAfterRerun'), ('I2','eventsWhenStopped')]:
            with self.subTest(field=key):
                data = deepcopy(self.raw['external-renderer.json'])
                row = next(r for r in data['rounds'][-1]['group3'] if r['case'].startswith(prefix))
                row[key] = 0
                with self.assertRaisesRegex(ValueError, 'group 3 disposition'):
                    rendering(data)

    def test_reason_coverage_identity_and_case_counts(self):
        for op in ('reason','record','duplicate','missing','coverage','unknown','session'):
            with self.subTest(op=op):
                data = deepcopy(self.raw['external-renderer.json'])
                r = data['rounds'][1]
                if op=='reason':
                    r['group3'][0]['reportedReasons'] = []
                elif op=='record':
                    r['group2'][0]['sameAsRecorded'] = False
                elif op=='duplicate':
                    r['group3'][1] = r['group3'][0]
                elif op=='missing':
                    r['group3'].pop()
                elif op=='coverage':
                    r['sessions'][0]['receipts'] -= 1
                elif op=='unknown':
                    r['sessions'][0]['unknown'] = False
                else:
                    r['sessions'][-1]['session'] += '-invented'
                with self.assertRaises(ValueError):
                    rendering(data)


if __name__ == '__main__':
    unittest.main()
