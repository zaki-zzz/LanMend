"""Offline controls for the fine-cli-1 to fine-cli-2 comparison."""
from copy import deepcopy
from pathlib import Path
import unittest

from checks import bridge_report as old
from checks import end_report as report
from checks.shared_page_archive import read, verify


class EndReportTests(unittest.TestCase):
    def setUp(self):
        # The 131073-byte plain case should now tie the 131072-byte plain
        # case. Construct this expectation without using the new locator.
        targets = [deepcopy(old.target(n)) for n in old.TARGETS]
        for sample in targets:
            edge = sample["cases"][2]
            for case in sample["cases"]:
                for order in ("ab", "ba"):
                    before = case[order][1]
                    after = edge[order][1] if case["prefix"] == 131073 else before
                    case[order] = [before.copy(), after.copy()]
        self.data = dict(schema=1, builds=["a" * 64, "b" * 64], targets=targets)

    def test_all_pairs_and_unchanged_historical_replay(self):
        prior = deepcopy(old.target(1))
        result = report.verify(self.data)
        self.assertEqual(old.target(1), prior)
        self.assertEqual((result["baseline"], result["observed"]), (16384, 0))
        self.assertEqual((result["improved"], result["tied"], result["worse"]), (6, 30, 0))
        for row, maps in zip(result["by_target"], (2936, 4468, 2688), strict=True):
            self.assertEqual(row, dict(improved=2, tied=10, worse=0,
                                       old_nonzero=4, new_nonzero=2, maps=maps))

    def test_archived_control_pairing(self):
        rows = verify(read(Path(__file__).parent / "checks/hosted-page.json"))
        original = deepcopy(rows)
        counts = report.compare_controls(self.data, rows)
        self.assertEqual(counts["zsync"], dict(fewer=0, tied=36, more=0))
        self.assertEqual(rows, original)
        rows["1-131073-plain-ab"][0] = 0
        with self.assertRaisesRegex(ValueError, "window baseline"):
            report.compare_controls(self.data, rows)

    def test_damage_and_order_must_match(self):
        for path, value in (
                (("builds", 0), self.data["builds"][1]),
                (("targets", 0, "donor_a"), "1" * 64),
                (("targets", 1, "cases", 2, "donor_b"), "2" * 64),
                (("targets", 2, "cases", 3, "ab", 0, 4), 16384),
                (("targets", 2, "cases", 3, "ab", 1, 0), False),
                (("targets", 0, "cases", 3, "ba", 1, 3), 0),
                (("targets", 1, "cases", 4, "ba", 1, 4), None),
                (("targets", 1, "cases", 5, "ba", 1, 5), "3" * 64)):
            with self.subTest(path=path):
                changed = deepcopy(self.data)
                entry = changed
                for key in path[:-1]:
                    entry = entry[key]
                entry[path[-1]] = value
                with self.assertRaises(ValueError):
                    report.verify(changed)
        case = self.data["targets"][1]["cases"][3]
        case["ab"], case["ba"] = case["ba"], case["ab"]
        with self.assertRaises(ValueError):
            report.verify(self.data)

    def test_middle_page_must_be_unique_and_at_predicted_position(self):
        page = b"Z" * old.PAGE
        chunk = b"A" * old.PAGE + page + b"B" * old.PAGE
        prefix = b"X" * (3 * old.RADIUS)
        right = prefix + chunk
        self.assertEqual(report.locate(chunk, right, len(chunk)), len(prefix))
        self.assertIsNone(report.locate(chunk, right + b"!", len(chunk)))
        # Extending the run by a byte creates two overlapping occurrences.
        self.assertIsNone(report.locate(chunk, prefix + chunk.replace(b"B", b"Z", 1), len(chunk)))
        ambiguous = page + b"Z" + right
        self.assertIsNone(report.locate(chunk, ambiguous, len(chunk)))
        self.assertEqual(report.locate(chunk, page + right, len(chunk)), -old.PAGE)


if __name__ == "__main__":
    unittest.main()
