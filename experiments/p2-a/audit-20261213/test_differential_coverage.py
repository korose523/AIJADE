"""Small artificial counts separate unavailable suites from disagreement and agreement."""
import unittest

import differential_coverage as dc


def sample():
    return {"run": dc.RUN, "publicBank": {"manifestSha256": dc.BANK, "tasksNotInBank": [],
            "tasksInRun": 4, "tasksRead": 4}, "tasks": 4, "tasksWithHiddenSuite": 3,
            "hiddenCases": 12, "candidates": 8, "disagreeing": 3, "tasksWithDisagreement": 2,
            "perTask": [{"task": k, "candidates": n, "hiddenCases": h, "disagreeing": d}
                        for k, n, h, d in (("a", 2, 6, 2), ("b", 3, 4, 1),
                                           ("c", 3, 2, 0), ("d", 5, 0, 0))]}


class TestCoverage(unittest.TestCase):
    def test_exclusions_and_mixed_tasks(self):
        result = dc.summarize(sample(), set("abcde"))
        counts = result["counts"]
        self.assertEqual((13, 8, 5, 3), tuple(counts[k] for k in
                         ("passingPairs", "eligiblePairs", "noSuitePairs", "disagreeingPairs")))
        self.assertEqual(1, counts["tasksWithoutPasses"])
        self.assertEqual(1, counts["agreementOnlyTasks"])
        self.assertEqual(2, counts["uniformDisagreementPairs"])
        self.assertEqual([{"task": "b", "pairs": 3, "disagreements": 1}], result["mixed"])
        self.assertEqual([{"task": "d", "pairs": 5}], result["noSuite"])

    def test_zero_coverage_is_not_evidence_of_agreement(self):
        doc = sample()
        doc["perTask"][-1]["disagreeing"] = 1
        with self.assertRaisesRegex(ValueError, "impossible"):
            dc.summarize(doc, set("abcde"))

    def test_task_identity(self):
        for task in ("a", "unknown"):
            doc = sample()
            doc["perTask"][2]["task"] = task
            with self.assertRaisesRegex(ValueError, "unknown or repeated"):
                dc.summarize(doc, set("abcde"))

    def test_header_mismatch(self):
        for k in ("tasks", "tasksWithHiddenSuite", "hiddenCases", "candidates",
                  "disagreeing", "tasksWithDisagreement"):
            with self.subTest(k=k):
                doc = sample()
                doc[k] += 1
                with self.assertRaises(ValueError):
                    dc.summarize(doc, set("abcde"))

    def test_bank_and_domain(self):
        for k, x in (("manifestSha256", "changed"), ("tasksRead", 3), ("tasksNotInBank", ["b"])):
            doc = sample()
            doc["publicBank"][k] = x
            with self.assertRaises(ValueError):
                dc.summarize(doc, set("abcde"))
        for x in (-1, 0, 2.0, True):
            doc = sample()
            doc["perTask"][0]["candidates"] = x
            with self.assertRaises(ValueError):
                dc.summarize(doc, set("abcde"))

    def test_all_sources_contribute_one_task_each(self):
        report, private = dc.reproduce(dc.ROOT.parent)
        self.assertFalse(private)
        for group in report["templates"].values():
            c = group["counts"]
            self.assertEqual(73, c["tasksWithSuite"] + c["tasksWithoutPasses"] + c["noSuiteTasks"])
            self.assertEqual(c["eligiblePairs"], c["mixedPairs"] + c["uniformDisagreementPairs"]
                             + c["agreementOnlyPairs"])


if __name__ == "__main__":
    unittest.main()
