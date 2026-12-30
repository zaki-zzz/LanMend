"""Independent anchor replay and strict accounting controls."""
from copy import deepcopy
import unittest

from checks import anchor_report as report


class AnchorTests(unittest.TestCase):
    def setUp(self):
        self.data = dict(schema=1, builds=["a"*64, "b"*64],
                         targets=[deepcopy(report.target(n)) for n in report.TARGETS])

    def test_primary_and_aligned_control(self):
        result = report.verify(self.data)
        self.assertEqual((result["baseline"], result["observed"]), (16384, 0))
        self.assertEqual(len(result["by_target"]), 4)
        for target, summary in zip(self.data["targets"], result["by_target"]):
            self.assertEqual(summary["worse"], 0)
            self.assertEqual(summary["improved"] + summary["tied"], 24)
            for order in ("ab", "ba"):
                old, new = target["cases"][0][order]
                self.assertEqual(old, new)
                self.assertEqual(new[0], 0)

    def test_no_usable_neighbour_leaves_a_gap(self):
        page = report.PAGE
        first = (0, 8 * page)
        tail = (8 * page, report.SIZE)
        a = report.Donor("a", 0, frozenset({tail}), frozenset(range(0, 4 * page, page)))
        b = report.Donor("b", 1, frozenset(), frozenset(range(4 * page, 8 * page, page)))
        for copies in ((a, b), (b, a)):
            old, new = report.rows([first, tail], copies, 123, "synthetic")
            self.assertEqual(old, new)
            self.assertEqual(new[0], 4 * page)

    def test_credit_drift_even_when_total_matches(self):
        row = self.data["targets"][0]["cases"][0]["ba"][1]
        row[1] -= 1
        row[2] += 1
        self.assertEqual(sum(row[:3]), report.SIZE)
        with self.assertRaises(ValueError):
            report.verify(self.data)

    def test_reject_missing_or_reordered_controls(self):
        for t in self.data["targets"]:
            t["cases"].reverse()
            with self.assertRaises(ValueError):
                report.verify(self.data)
            t["cases"].reverse()
        self.data["targets"][-1]["cases"].pop()
        with self.assertRaises(ValueError):
            report.verify(self.data)

    def test_digests_limits_and_types(self):
        for path, value in (
            (("schema",), True),
            (("builds", 1), self.data["builds"][0]),
            (("builds", 0), "not a digest"),
            (("targets", 0, "donor_a"), "f" * 64),
            (("targets", 3, "cases", 0, "prefix"), False),
            (("targets", 0, "cases", 5, "ba", 0, 4), 16384),
            (("targets", 1, "cases", 3, "ab", 1, 0), 0.0),
            (("targets", 3, "cases", 2, "donor_b"), "0" * 64),
            (("targets", 2, "cases", 6, "ab", 1, 3), 0),
            (("targets", 3, "cases", 7, "ba", 1, 5), "0" * 64),
        ):
            with self.subTest(path=path):
                entry = self.data
                for k in path[:-1]:
                    entry = entry[k]
                previous = entry[path[-1]]
                entry[path[-1]] = value
                with self.assertRaises(ValueError):
                    report.verify(self.data)
                entry[path[-1]] = previous


if __name__ == "__main__":
    unittest.main()
