"""Run with python -IB checks/test_repair_replay.py on a clean checkout."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
if not __package__:
    sys.path.insert(0, str(HERE.parent))
from checks.repair_replay import replay


class RepairReplayTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = json.loads((HERE / "repair-win.json").read_bytes())

    def test_paired_costs(self):
        rows = replay(self.record)
        self.assertEqual(rows["first"], dict(whole=4194304, repair=4096, maps=3096))
        self.assertEqual(rows["intact"], dict(whole=0, repair=0, maps=0))
        for name in ("missing", "truncated", "zero"):
            self.assertEqual(rows[name], dict(whole=4194304, repair=4194304,
                                              maps=6232 if name == "zero" else 0))

    def test_inconsistent_evidence(self):
        for path, value in (
            ("source_sha256", "a" * 64),
            ("exe_sha256", 10 ** 63),
            ("cases.first.whole.plan.Received", 4096),
            ("cases.first.repair.receipt.Received", 4096.0),
            ("cases.first.repair.plan.Recovered", 0),
            ("cases.first.repair.plan.Checkpoint", 8384512),
            ("cases.first.repair.below_rejected", 1),
            ("cases.first.whole.sha256", "0" * 64),
            ("cases.truncated.repair.sha256", "f" * 64),
            ("cases.missing.before", [None, None]),
            ("cases.zero.after", self.record["cases"]["first"]["before"]),
            ("cases.zero.repair.plan.MapBytes", 3096),
        ):
            with self.subTest(field=path), self.assertRaises(ValueError):
                obj = deepcopy(self.record)
                target = obj
                *parent, field = path.split(".")
                for key in parent:
                    target = target[key]
                target[field] = value
                replay(obj)

    def test_missing_control(self):
        obj = deepcopy(self.record)
        del obj["cases"]["zero"]
        with self.assertRaises(ValueError):
            replay(obj)


if __name__ == "__main__":
    unittest.main()
