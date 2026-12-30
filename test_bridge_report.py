"""Offline controls for the no-neighbour bridge and its two-copy accounting."""
from copy import deepcopy
import unittest

from checks import bridge_report as report


class BridgeReportTests(unittest.TestCase):
    def setUp(self):
        self.data = dict(schema=1, builds=["a"*64, "b"*64],
                         targets=[deepcopy(report.target(n)) for n in report.TARGETS])

    def test_every_prefix_and_damage_control_in_both_orders(self):
        result = report.verify(self.data)
        self.assertEqual((result["baseline"], result["observed"]), (16384, 0))
        self.assertEqual([t["n"] for t in self.data["targets"]], [1, 5, 6])
        for t, summary, maps in zip(self.data["targets"], result["by_target"],
                                    (2936, 4468, 2688), strict=True):
            self.assertEqual(summary, dict(improved=10, tied=2, worse=0, old_nonzero=12,
                                           new_nonzero=4, maps=maps))
            self.assertEqual([x["prefix"] for x in t["cases"]],
                             [0, 65536, 131072, 131073, 65536, 65536])
            self.assertEqual([x["kind"] for x in t["cases"]],
                             ["plain"] * 4 + ["shared", "trailing"])
            for case, expected in zip(t["cases"], (0, 0, 0, 16384, 4096, 0), strict=True):
                for order in ("ab", "ba"):
                    for row, limit in zip(case[order], (16384, expected), strict=True):
                        credits = [4194304 - 16384, 16384 - limit]
                        if order == "ba":
                            credits.reverse()
                        self.assertEqual(row, [limit, *credits, maps,
                                               limit - 1 if limit else None, t["sha256"]])

    def test_search_boundary_and_overlapping_ambiguity(self):
        page = b"Z" * 4096
        centre = 131072
        self.assertEqual(report.locate(page, page, centre), 0)
        self.assertEqual(report.locate(b"A" * 262144 + page, page, centre), 262144)
        self.assertIsNone(report.locate(b"A" * 262145 + page, page, centre))
        self.assertIsNone(report.locate(page[:-1], page, centre))
        self.assertIsNone(report.locate(page + b"Z", page, centre))
        self.assertIsNone(report.locate(page + b"A" + page, page, centre))

    def test_credit_drift_with_constant_total(self):
        row = self.data["targets"][1]["cases"][5]["ba"][1]
        row[1] += 1
        row[2] -= 1
        self.assertEqual(sum(row[:3]), 4194304)
        with self.assertRaises(ValueError):
            report.verify(self.data)

    def test_incomplete_and_reordered_receipts(self):
        cases = self.data["targets"][2]["cases"]
        cases.reverse()
        with self.assertRaises(ValueError):
            report.verify(self.data)
        cases.reverse()
        cases.pop()
        with self.assertRaises(ValueError):
            report.verify(self.data)

    def test_modified_evidence_is_rejected(self):
        for path, value in (
                (("schema",), True),
                (("builds", 0), "not a digest"),
                (("builds", 1), self.data["builds"][0]),
                (("targets", 0, "sha256"), "1"*64),
                (("targets", 1, "donor_a"), "2"*64),
                (("targets", 2, "cases", 1, "donor_b"), "3"*64),
                (("targets", 0, "cases", 0, "prefix"), False),
                (("targets", 1, "cases", 4, "kind"), "plain"),
                (("targets", 1, "cases", 2, "ba", 1, 0), 0.0),
                (("targets", 2, "cases", 3, "ab", 1, 3), 0),
                (("targets", 0, "cases", 4, "ba", 1, 4), 4096),
                (("targets", 0, "cases", 1, "ab", 0, 4), None),
                (("targets", 0, "cases", 5, "ab", 1, 5), "4"*64)):
            with self.subTest(path=path):
                changed = deepcopy(self.data)
                entry = changed
                for key in path[:-1]:
                    entry = entry[key]
                entry[path[-1]] = value
                with self.assertRaises(ValueError):
                    report.verify(changed)


if __name__ == "__main__":
    unittest.main()
