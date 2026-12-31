"""Record replay checks, including range errors that leave totals unchanged."""
import json
import unittest
from pathlib import Path

from checks import release_report as report


class ReleaseReportTests(unittest.TestCase):
    def setUp(self):
        self.raw = dict(report.reports())["windows"]
        self.fixture = report.d.load()["windows"]

    def check(self):
        return report.summarize("windows", self.raw, self.fixture)

    def test_measured_grid(self):
        summary = report.replay()
        self.assertEqual(summary.pop("windows_repeat"), {"cases": 140, "differences": []})
        self.assertEqual(set(summary), {"linux", "macos", "windows"})
        for result in summary.values():
            self.assertEqual(result["cases"], 140)
            self.assertEqual(result["counterexamples"], [])
            self.assertEqual(result["cli_file_bytes"], 0)
            self.assertEqual(result["zsync"]["4096"]["file_bytes"], 320 * 4096)
            self.assertEqual(result["zsync"]["4096"]["nonempty"], 120)
            self.assertEqual(result["zsync"]["1024"]["file_bytes"], 0)

    def test_wrong_pages_same_byte_count(self):
        self.raw["cases"]["0246-ab"]["4096"]["ranges"] = [[4096, 32768]]
        # The replay must surface a prediction failure without discarding the row.
        self.assertEqual(self.check()["counterexamples"], ["0246-ab"])

    def test_duplicate_interval_same_byte_count(self):
        self.raw["cases"]["0136-ab"]["4096"]["ranges"] = [[8192, 16384], [8192, 12288]]
        self.assertEqual(self.check()["counterexamples"], ["0136-ab"])

    def test_incomplete(self):
        self.raw["cases"].pop("4567-ba")
        with self.assertRaises(ValueError):
            self.check()

    def test_wrong_order_and_bad_accounting(self):
        row = self.raw["cases"]["0246-ab"]
        row["donors"].reverse()
        with self.assertRaises(ValueError):
            self.check()
        row["donors"].reverse()
        row["cli"][2] += 1
        with self.assertRaises(ValueError):
            self.check()
        row["cli"][2] -= 1
        row["4096"]["payload"] += 1
        with self.assertRaises(ValueError):
            self.check()

    def test_view_credit_and_embedded_data(self):
        page = (Path(__file__).resolve().parent / "release-pages.html").read_text(encoding="utf8")
        self.assertEqual(report.verify_view(page), 420)
        data = report.projection()
        self.assertEqual(data["windows"]["0246-ba"]["cli"][2:], [3852134, 342170])
        data["windows"]["0246-ba"]["cli"][2:] = [342170, 3852134]
        altered = '<script id="rows" type="application/json">' + json.dumps(data) + '</script>'
        with self.assertRaises(ValueError):
            report.verify_view(altered)
