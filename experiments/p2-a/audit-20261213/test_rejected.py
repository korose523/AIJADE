import unittest
from rejected import FILES, validate


class PriorStarts(unittest.TestCase):
    def setUp(self):
        self.row = {"skillId": "s", "execOk": False, "reused": False, "step": 0}
        self.call = {"warmUp": True, "step": 0, "callIndexInLoad": 0}
        self.data = dict(zip(FILES, ([self.row], [self.row.copy()], [self.call])))

    def check(self):
        validate(self.data, warmup=True, steps=1, calls=1)

    def test_captured_warmup(self):
        self.check()

    def test_dropped_warmup(self):
        self.call["warmUp"] = False
        with self.assertRaises(ValueError):
            self.check()

    def test_reordered_call(self):
        self.call["callIndexInLoad"] = 1
        with self.assertRaises(ValueError):
            self.check()

    def test_program_switched(self):
        self.row["skillId"] = "other"
        with self.assertRaises(ValueError):
            self.check()

    def test_extra_row(self):
        self.data[FILES[1]].append(self.row.copy())
        with self.assertRaises(ValueError):
            self.check()
