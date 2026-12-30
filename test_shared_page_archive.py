from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from checks import shared_page_archive as archive


class PageArchiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = archive.read(Path(__file__).parent / "checks/hosted-page.json")

    def test_equal_and_losing_controls_count(self):
        rows = archive.verify(self.data)
        self.assertEqual(rows["1-65536-plain-ab"], [0, 0, 6355, 8192, 4096, 16384])
        self.assertEqual(rows["6-131073-plain-ba"], [16384, 0, 6355, 40903, 20479, 81919])
        counts = archive.summary(rows)
        self.assertEqual(counts["zsync"], dict(fewer=0, tied=30, more=6))
        self.assertEqual(counts["rsync_1024"], dict(fewer=30, tied=3, more=3))
        for label, result in counts.items():
            self.assertEqual(sum(result.values()), 36, label)
        rows.pop("1-65536-shared-ab")
        with self.assertRaisesRegex(ValueError, "incomplete"):
            archive.summary(rows)

    def test_rejects_provenance_and_counter_changes(self):
        for path, value in (
            (("run",), 1),
            (("revision",), "0" * 40),
            (("hosts", "Linux", "builds", 0), "1" * 64),
            (("hosts", "Windows", "files", "bridge.json"), "0" * 64),
            (("hosts", "macOS", "archive_id"), 0),
            (("controls", "cases", "6-65536-shared-ba", "zsync", "control"), 1),
            (("controls", "cases", "1-131073-plain-ab", "rsync", "1024", "matched"), 12),
        ):
            with self.subTest(path=path):
                data = deepcopy(self.data)
                obj = data
                for name in path[:-1]:
                    obj = obj[name]
                obj[path[-1]] = value
                with self.assertRaises(ValueError):
                    archive.verify(data)

    def test_checks_optional_zip_digest_before_reading(self):
        with TemporaryDirectory() as tmp:
            for name in self.data["hosts"]:
                (Path(tmp) / (name + ".zip")).write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "archive digest"):
                archive.verify(self.data, Path(tmp))
