"""Recount controls are synthetic with the exception of labeled frozen-input checks."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

from read_archive import digest, failed_counts, fnv, verdict, check_log, GATES, receipt
from task_overlap import describe
from report import interval, validate, values, load_counts, same

ROOT = Path(__file__).resolve().parent


class Controls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frozen=load_counts(ROOT/'clusters.json')

    def test_tasks(self):
        rows=self.frozen['runs']['A']['clusters']['sv1-ef1']
        validate(rows)
        for action in ('missing','dup','float','moved'):
            bad=deepcopy(rows)
            if action=='missing':
                bad.pop()
            if action=='dup':
                bad[2]=bad[3]
            if action=='float':
                bad[0][1]=0.0
            if action=='moved':
                bad[0][5]=bad[0][3]+1
            with self.assertRaises(ValueError):
                validate(bad)

    def test_cluster_binding(self):
        raw=(ROOT/'clusters.json').read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'new'
            path.write_bytes(raw.replace(b'\n', b'\r\n'))
            self.assertEqual(load_counts(path),self.frozen)
            obj=deepcopy(self.frozen)
            obj['runs']['B']['clusters']['sv1-ef1'][0][1]+=1
            path.write_text(json.dumps(obj))
            with self.assertRaises(ValueError):
                load_counts(path)

    def test_format(self):
        for text,expected in [(' PASS.',('pass',True)), ('fAil',('fail',True)),('',('fail',False)),
                              ('PASSING',('fail',False)),('A PASS',('fail',False)),('PASS_2',('fail',False))]:
            self.assertEqual(verdict(text),expected)

    def test_one_source_can_fail_two_tasks(self):
        r=failed_counts({('alpha','x'),('beta','x'),('beta','z')})
        self.assertEqual((r['taskCodePairs'],r['uniqueSourceTexts']),(3,2))
        self.assertEqual(r['crossTaskRepeats'],[dict(tasks=['alpha','beta'],codeSha256=digest(b'x'))])

    def test_log(self):
        start='[main-run-B] gate PASS '+GATES['B'][1]+' at 10:05\n'
        end='[main-run-B] runner exit=0 after 166 minutes\n'
        self.assertEqual(check_log(start+end,'B')['runnerExit'],0)
        for content in (end+start,start+end+end,start,start+end.replace('exit=0','exit=1')):
            with self.assertRaises(ValueError):
                check_log(content,'B')

    def test_crlf_does_not_waive_receipt_integrity(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'record'
            raw=b'{\r\n "status": "ok"\r\n}\n'
            h=digest(raw)
            for body in [raw,raw.replace(b'\r\n',b'\n')]:
                path.write_bytes(body)
                self.assertEqual(receipt(path,h)[0]['status'],'ok')
            path.write_bytes(b'{"status":"ok"}\n')
            with self.assertRaises(ValueError):
                receipt(path,h)

    def test_bca_paired(self):
        z=interval([(1,3,1,3),(2,1,2,1),(4,2,4,2),(3,3,3,3)],iterations=400)
        self.assertEqual(z['separationExploratory']['bca95'],[0.0,0.0])
        self.assertIsNone(values((5,0,1,0))['separationExploratory'])
        all_yes=interval([(1,1,0,0)]*5,iterations=400)
        self.assertEqual(all_yes['falsePass']['bca95'],[1.,1.])
        self.assertIsNone(all_yes['falseOmission']['estimate'])
        self.assertIsNone(all_yes['falseOmission']['bca95'])

    def test_comparison(self):
        self.assertTrue(same({'x':[1.0]}, {'x':[1.0+1e-14]}))
        for actual,expected in ((True,1),(None,0),({},{"a":0}),([1],[1,2]),(1.,1.001)):
            self.assertFalse(same(actual,expected))

    def test_utf16_hash(self):
        self.assertEqual(fnv('a'),'e40c292c')
        self.assertEqual(fnv('😀'),fnv('\ud83d\ude00'))

    def test_marginal_gap_with_no_within_task_contrast(self):
        r=describe([[10,0,0,0],[0,0,0,10],[0,0,1,4],[3,1,0,0]])
        self.assertGreater(r['pooled'],0)
        self.assertEqual((r['higher'],r['tied'],r['lower']),(0,2,0))
        self.assertEqual(r['equalWeightAmongBoth'],0.0)
        self.assertEqual((r['alwaysPassAmongBoth'],r['neverPassAmongBoth']),(1,1))

    def test_zero_support_is_undefined(self):
        r=describe([[10,0,0,0],[0,1,0,0]])
        self.assertIsNone(r['equalWeightAmongBoth'])
        self.assertIsNone(r['pooledAmongBoth'])
        self.assertEqual(r['bothTasks'],0)

    def test_task_weights_and_exact_ties(self):
        r=describe([[1,2,2,4],[0,8,8,8],[1,0,0,1]])
        self.assertEqual((r['higher'],r['tied'],r['lower']),(1,1,1))
        self.assertAlmostEqual(r['equalWeightAmongBoth'],1/6)
        self.assertNotEqual(r['equalWeightAmongBoth'],r['pooled'])

    def test_population_and_target(self):
        archive=json.loads((ROOT/'report.json').read_text())
        cells=archive["cells"]
        self.assertEqual(len(cells),8)
        self.assertEqual([k for k,v in cells.items() if v.get("registeredTargetMet") is not None],['A/sv1-ef1'])
        self.assertEqual(sum(v.get('nonConforming',0) for v in cells.values()),351)
        for t,n in [('A',3478),('B',1366)]:
            self.assertEqual(sum(v.get('primary',{}).get('n',0) for k,v in cells.items() if k.startswith(t)),n)
        self.assertEqual(sum('primary' not in c for c in cells.values()),4)


if __name__ == '__main__':
    unittest.main()
