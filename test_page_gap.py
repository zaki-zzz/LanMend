"""Verify every displayed case, the exploratory Linux run and the single-page design."""
import json
from pathlib import Path
import unittest

from checks import page_gap


class PageGapTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parent
        cls.page = (root / "page-gap.html").read_text(encoding="utf-8")
        cls.data = root / "checks" / "page-placement.json"
        cls.raw = cls.data.read_bytes().replace(b"\r\n", b"\n")
        cls.hosted = page_gap.read(root / "checks" / "hosted-page.json")

    def test_archived_results(self):
        result = page_gap.verify(self.page, self.raw, page_gap.read(self.data), self.hosted)
        self.assertEqual(result["views"], 36)
        single = result["placement"]["by_pattern"]["single"]
        self.assertEqual(single["4096"]["http_bytes"], 6 * 28672)
        self.assertEqual(single["1024"]["http_bytes"], 0)
        self.assertEqual(single["1024"]["control_bytes"], 6 * 24787)
        self.assertEqual(single["4096"]["control_bytes"], 6 * 6355)

    def test_mismatched_diagram_and_changed_receipt(self):
        data = json.loads(self.raw)
        with self.assertRaisesRegex(ValueError, "placement digest"):
            page_gap.verify(self.page, self.raw + b" ", data, self.hosted)
        with self.assertRaisesRegex(ValueError, "embedded measurements"):
            page_gap.verify(self.page.replace("28672", "0", 1), self.raw, data, self.hosted)

    def test_design_and_offline_assets(self):
        for required in ("#f6f7f4", "#142f2d", "font-variant-numeric:tabular-nums",
                         ":focus-visible", "text-autospace:normal", ":lang(zh){letter-spacing:0}",
                         "default-src 'none'", "text-spacing-trim:space-first"):
            self.assertIn(required, self.page)
        for external in ("<script src=", "box-shadow", "text-shadow", "fetch(", "XMLHttpRequest"):
            self.assertNotIn(external, self.page)
