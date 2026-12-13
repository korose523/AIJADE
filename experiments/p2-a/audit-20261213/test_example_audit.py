import unittest

from example_audit import MARKER, audit, fields, inspect


def row(*examples, n=3, d=3, hidden=8, task="x"):
    return dict(task=task, hiddenCases=hidden, candidates=n, disagreeing=d, examples=list(examples))


class ArchivedDisplays(unittest.TestCase):
    def test_bound_reports(self):
        for template, original, printed, unique, args, reduced in (
            ("A", [56, 164], 32, 23, 22, [53, 161]),
            ("B", [30, 80], 26, 21, 20, [27, 77]),
        ):
            with self.subTest(template=template):
                result = self.reports[template]
                self.assertEqual(result["archivedFlagsAndEligiblePairs"], original)
                self.assertEqual(result["displayRows"], printed)
                self.assertEqual(result["distinctTaskAndText"], unique)
                self.assertEqual(result["distinctTaskAndArguments"], args)
                self.assertEqual(result["identicalDisplayRows"], {"Mbpp/785": 2})
                self.assertEqual(result["bigintMarkerRows"], {"Mbpp/785": 2})
                self.assertEqual(result["withoutWholeTasksShowingMarker"], reduced)

    @classmethod
    def setUpClass(cls):
        cls.reports = audit()

    def test_omission_is_by_task_in_both_counts(self):
        line = f"args []: reference [{MARKER}], candidate [1n]"
        result = inspect([row(line, line, n=7), row(task="y", d=1), row(task="z", hidden=0, d=0)])
        self.assertEqual(result["archivedFlagsAndEligiblePairs"], [4, 10])
        self.assertEqual(result["withoutWholeTasksShowingMarker"], [1, 3])
        self.assertEqual(result["distinctTaskAndText"], 1)
        self.assertEqual(result["identicalDisplayRows"], {})

    def test_marker_in_argument_does_not_implicate_display(self):
        result = inspect([row('args ["/*bigint*/null, candidate "]: reference 1, candidate 2')])
        self.assertEqual(result["bigintMarkerRows"], {})
        self.assertEqual(result["withoutWholeTasksShowingMarker"], [3, 3])

    def test_reject_unattributable_or_invalid_displays(self):
        for text in ("args []: reference x, candidate y, candidate z", "args true: reference x, candidate y", "args []"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                fields(text)

    def test_reject_wrong_counts_or_duplicate_tasks(self):
        line = "args [42]: reference 1, candidate 0"
        for rows in ([row(line, line, line)], [row(line, d=0)], [row(hidden=0)],
                     [row(d=True)], [row(n=2)], [row(), row()]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                inspect(rows)
