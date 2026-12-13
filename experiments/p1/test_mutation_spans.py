"""Regression tests for the derived coordinates and Table 3 file sensitivity calculations.

Run next to check_mutation_spans.py with Python 3.9+ in a clone, or from the extracted kit.
"""
import copy
import os
import json
from pathlib import Path
import unittest
import check_mutation_spans as audit


class MutationSpanTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        here = Path(__file__).resolve().parent
        kit = here.parent.parent if (here.parent.parent / 'inputs' / audit.PLAN).exists() else None
        repo = os.environ.get('AIJADE_HISTORY_CLONE')
        cls.data = audit.load(repo=repo, kit=kit)

    def assert_invalid(self, mutate):
        data = copy.deepcopy(self.data)
        mutate(*data)
        with self.assertRaises(ValueError):
            audit.recount(*data)

    def test_all_rows_and_omissions(self):
        report = audit.recount(*self.data)
        self.assertEqual(report,json.loads((audit.HERE/'mutation-composition.json').read_bytes()))
        self.assertEqual(report['rows'], report['distinctChangedFiles'])
        self.assertEqual(report['sharedFileLineOperatorGroupsInSubset'],4)
        self.assertEqual(report['subsetItemsSharingAGroup'],5)
        for matrix, counts in report['matrices'].items():
            self.assertEqual(counts['pooled']['executed'], {'drift':570,'gate':263}[matrix])
            self.assertEqual(counts['pooled']['killed'], {'drift':406,'gate':70}[matrix])
            for omit, rec in counts['omissions'].items():
                # Independent direct filter. The main calculation subtracts a file counter from the total.
                verdicts = [(x[6] or x[5]) for x in self.data[2]['mutants']
                            if x[0].startswith(matrix+'-') and x[1]!=omit]
                k = verdicts.count('Killed')
                ex = k + verdicts.count('Survived')
                all_scored = ex + verdicts.count('NoCoverage')
                self.assertEqual([rec['killed'],rec['executed'],rec['scored']],[k,ex,all_scored])
                self.assertAlmostEqual(k/ex, rec['amongExecuted'],places=5)
                self.assertAlmostEqual(k/all_scored, rec['amongScored'],places=5)

    def test_no_executed_denominator(self):
        c = audit.Counter(NoCoverage=11,CompileError=2)
        self.assertIsNone(audit.score(c)['amongExecuted'])
        self.assertEqual(audit.score(c)['amongScored'],0)

    def test_position_outside_file(self):
        self.assert_invalid(lambda m,*_:m['rows'][0].__setitem__(2,1000000))

    def test_non_integer_column(self):
        self.assert_invalid(lambda m,*_:m['rows'][0].__setitem__(1,True))

    def test_process_status(self):
        def change(meta,source,ledger,labels):
            row=next(v for v in ledger['mutants'] if v[6]=='Killed')
            row[6]='Survived'
        self.assert_invalid(change)

    def test_replacement_tamper(self):
        self.assert_invalid(lambda m,*_:m['rows'][0].__setitem__(4,'changed by fixture'))

    def test_source_tamper(self):
        self.assert_invalid(lambda m,src,*_:src.__setitem__(next(iter(src)),b'changed'))

    def test_missing_key(self):
        self.assert_invalid(lambda m,*_:m['rows'].pop())

    def test_duplicated_key(self):
        self.assert_invalid(lambda m,*_:m['rows'].__setitem__(1,m['rows'][0]))

    def test_mislabeled_matrix(self):
        self.assert_invalid(lambda m,src,ledger,reading:reading['rows'][0].update(matrix='other'))

    def test_survivor_mislink(self):
        self.assert_invalid(lambda m,src,ledger,reading:reading['rows'][0].update(line=0))

    def test_changed_result_digest(self):
        self.assert_invalid(lambda m,*_:m['rows'][0].__setitem__(5,'0'*64))

    def test_substituted_origin(self):
        self.assert_invalid(lambda m,*_:m.update(runCommit='f'*40))


if __name__=='__main__':
    unittest.main()
