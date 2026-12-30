import unittest

from checks import offset_report as report


class TestOffsetReport(unittest.TestCase):
    def setUp(self):
        self.data = report.expected("a" * 64, "b" * 64)

    def test_totals(self):
        result = report.verify(self.data)
        self.assertEqual(result["maps"], 1180)
        self.assertEqual(len(result["bytes_by_case"]), 12)
        for key, needed in (("complementary", 0), ("shared", 4096), ("identical", 16384)):
            for order in ("ab", "ba"):
                name = key + "_" + order
                self.assertEqual(result["bytes_by_case"]["aligned_" + name], [needed, needed])
                self.assertEqual(result["bytes_by_case"]["shifted_" + name], [16384, needed])

    def test_split_final_chunk(self):
        for mode, restored in (("old", 0), ("new", 16384)):
            cases = self.data[mode]["cases"]
            self.assertEqual(cases["shifted_complementary_ab"]["plan"]["Copies"],
                             [report.SIZE - 16384, restored])
            self.assertEqual(cases["shifted_complementary_ba"]["plan"]["Copies"],
                             [report.SIZE - 16384 - 108783, 108783 + restored])

    def test_reject_tampered_receipts(self):
        for path, value in (
            (("new", "binary_sha256"), "a" * 64),
            (("old", "binary_sha256"), "short"),
            (("source_sha256",), "0" * 64),
            (("schema",), True),
            (("old", "cases", "shifted_shared_ab", "refused_cap"), 4095),
            (("new", "cases", "aligned_identical_ab", "actual", "Received"), 16384.0),
            (("new", "cases", "shifted_shared_ba", "plan", "MapBytes"), 1179),
            (("new", "cases", "shifted_shared_ba", "plan", "Received"), 1),
            (("new", "cases", "shifted_shared_ba", "after", 0), "0" * 64),
            (("new", "cases", "shifted_identical_ab", "output_sha256"), "0" * 64),
            (("new", "cases", "shifted_complementary_ab", "limit"), False),
            (("new", "cases", "shifted_complementary_ba", "refused_cap"), -1),
        ):
            with self.subTest(path=path):
                data = report.expected("a" * 64, "b" * 64)
                row = data
                for k in path[:-1]:
                    row = row[k]
                row[path[-1]] = value
                with self.assertRaises(ValueError):
                    report.verify(data)

    def test_reject_misattribution_even_when_total_is_correct(self):
        plan = self.data["new"]["cases"]["shifted_complementary_ba"]["plan"]
        plan["Copies"][0] += 108783
        plan["Copies"][1] -= 108783
        self.assertEqual(sum(plan["Copies"]), report.SIZE)
        with self.assertRaises(ValueError):
            report.verify(self.data)

    def test_reject_missing_aligned_control(self):
        self.data["old"]["cases"].pop("aligned_shared_ab")
        with self.assertRaises(ValueError):
            report.verify(self.data)


if __name__ == "__main__":
    unittest.main()
