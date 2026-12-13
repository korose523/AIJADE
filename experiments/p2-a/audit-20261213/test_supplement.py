"""Regression tests for request order, model identity and late interval estimates."""
import json
import unittest

from position_counts import HERE, components, position_row
from supplement import identify, compare, interpret_program, rates, tally, wilson, ERROR_GAP
from read_archive import MODEL


class RepetitionTests(unittest.TestCase):
    def test_first_assignment_crosses_feedback_boundary(self):
        row = [9, 0, *position_row([(0, True), (0, False), (1, False), (1, False)])]
        entry = interpret_program(row, 1)
        self.assertEqual(entry["first"], [0]*4)
        self.assertEqual(entry["observed"], [0,0,0,2])
        self.assertEqual(entry["distinct"], [0,0,0,1])
        self.assertEqual(entry["allFirst"], [0,2,0,0])
        self.assertEqual(entry["allLaterKeepSingleton"], entry["observed"])
        self.assertEqual(interpret_program(row, 2)["observed"], [0,1,0,3])

    def test_singletons_cannot_supply_observed_later_calls(self):
        row = interpret_program([2,1,1,0,0,0,0,0], 2)
        self.assertEqual(row["first"], [0,0,1,0])
        self.assertEqual(row["later"], [0,0,0,0])
        self.assertEqual(row["allLaterKeepSingleton"], row["observed"])

    def test_discordant_later_verdicts_stop_the_conversion(self):
        with self.assertRaisesRegex(ValueError, "later decisions disagree"):
            interpret_program([2,1,1,0,1,0,0,1], 2)

    def test_non_integer_or_malformed_counts(self):
        for row in [[0]*7, [1,0,1,1,-1,0,0,0], [True,0,0,0,0,0,0,0], [73,0,0,0,0,0,0,0]]:
            with self.assertRaises(ValueError):
                interpret_program(row, 0)

    def test_source_change_is_not_necessarily_a_label_change(self):
        rows = {0: ("a","code1",True), 1: ("a","code2",True)}
        pilot = {k: {"promptSha256":"a","candidates":[{"codeSha256":"code0"}],"usable":[k == 0]}
                 for k in rows}
        result = components(rows, pilot)
        self.assertEqual((result["differentSource"], result["differentUsability"]), (2,1))
        self.assertEqual(result["pilotUnusableToUsable"], 1)

    def test_model_identity_paired_with_digest(self):
        fixture = {"config":{"model":"llama3.1:8b"},
                   "sampling":{"model":"llama3.1:8b","modelDigest":MODEL}}
        self.assertEqual(identify("8B", fixture)["template"], "A")
        with self.assertRaisesRegex(ValueError, "archive model"):
            identify("7B-control-A",fixture)
        fixture["sampling"]["modelDigest"] = "other"
        with self.assertRaisesRegex(ValueError, "different Llama"):
            identify("8B",fixture)


class IntervalTests(unittest.TestCase):
    def test_descriptive_only_wilson(self):
        self.assertIsNone(wilson(0,0))
        self.assertEqual(wilson(0,3)[0], 0)
        self.assertEqual(wilson(3,3)[1], 1)
        self.assertAlmostEqual(wilson(1,1)[0], .2065493144)

    def test_leave_one_out_undefined_is_visible(self):
        result,_ = tally([[1,0,0,0],[1,0,0,0],[0,1,0,0]], 42, 300)
        self.assertIsNone(result["rates"]["falsePass"]["bca95"])
        self.assertEqual(result["rates"][ERROR_GAP]["definedDeletions"], 2)
        self.assertLess(result["rates"][ERROR_GAP]["definedDraws"], 300)

    def test_drop_undefined_pairs_before_subtracting(self):
        def fixture(vals):
            return {"rates":{"x":{"estimate":0}}}, {"x":vals}
        x = compare(fixture([1,None,.5]*101),fixture([None,1,.5]*101))
        self.assertEqual(x["x"]["definedDraws"], 101)
        self.assertEqual(x["x"]["independentPercentile95"], [0,0])

    def test_two_distinct_contrasts(self):
        gap = rates((226,185,638,748))[ERROR_GAP]
        self.assertAlmostEqual(gap,638/864 - 185/933)
        self.assertNotAlmostEqual(gap,226/864 - 185/933)

    def test_pinned_pooled_totals_and_unchanged_requests(self):
        body = json.loads((HERE/"supplement.json").read_bytes())
        for t, expected in (("A",[435,299,1239,1505]), ("B",[852,514,0,0])):
            data = body["public73"][t]
            self.assertEqual(data["changedVerdict"],0)
            cells = data["cells"]["pooled-verification-cells"]
            for k in ("observed","allFirst","allLaterKeepSingleton"):
                self.assertEqual(cells[k]["tpFpFnTn"], expected)
            self.assertEqual([a+b for a,b in zip(cells["first"]["tpFpFnTn"],
                                                 cells["later"]["tpFpFnTn"])],expected)
        self.assertEqual(body["archive"]["8B"]["cells"]["pooled-verification-cells"]
                         ["observed"]["tpFpFnTn"],[672,76,1,21])
        self.assertEqual(body["archive"]["7B-control-A"]["cells"]["pooled-verification-cells"]
                         ["observed"]["tpFpFnTn"],[654,70,68,60])
