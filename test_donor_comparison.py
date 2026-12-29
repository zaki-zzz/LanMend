"""Corruptions of the public receipts must not survive replay."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from checks.donor_comparison import REPORT, encoded, read, verify


class DonorComparison(unittest.TestCase):
    def test_same_payload_and_loss(self):
        report = verify(read(REPORT))
        self.assertEqual(len(report["hosts"]), 3)
        self.assertEqual(report["map_per_scan"], 1180)
        self.assertEqual(report["local_zsync_control"], 6354)
        rows = report["payload"]
        self.assertEqual(rows["complementary"]["joined"], 0)
        self.assertEqual(rows["shared"]["joined"], 4096)
        for row in rows.values():
            self.assertEqual(row["joined"], row["zsync"])
        self.assertGreater(rows["identical"]["joined"], rows["identical"]["rsync"]["1024"])

    def test_archive_and_platform_identity(self):
        for field in ["joined_sha256", "old", "page_binary", "zip_sha256", "id"]:
            data = read(REPORT)
            data["hosts"]["linux"][field] = data["hosts"]["windows"][field]
            with self.subTest(field=field), self.assertRaises(ValueError):
                verify(data)
        data = read(REPORT)
        del data["hosts"]["darwin"]
        with self.assertRaises(ValueError):
            verify(data)

    def test_receipts_with_recomputed_hash(self):
        for name, path, value in (
            ("rsync", ("runs", "default", "matched"), 4194304),
            ("rsync", ("runs", "4096", "literal"), 4096),
            ("rsync", ("runs", "1024", "output_sha256"), "1"*64),
            ("zsync", ("payload",), 0),
            ("zsync", ("requests",), True),
            ("zsync", ("control",), 1180),
            ("zsync", ("after", 1), "2"*64),
            ("rsync", ("donors", 0), "3"*64),
        ):
            data = read(REPORT)
            row = data[name]["cases"]["shared_ba"]
            for part in path[:-1]:
                row = row[part]
            row[path[-1]] = value
            data[name + "_sha256"] = sha256(encoded(data[name])).hexdigest()
            with self.subTest(path=path), self.assertRaises(ValueError):
                verify(data)

    def test_missing_or_changed_control(self):
        for name in ("rsync", "zsync"):
            data = read(REPORT)
            data[name+"_sha256"] = "0"*64
            with self.assertRaises(ValueError):
                verify(data)
            data = read(REPORT)
            del data[name]["cases"]["identical_ba"]
            with self.assertRaises(ValueError):
                verify(data)

    def test_original_archive_must_match(self):
        with TemporaryDirectory() as temp:
            data = read(REPORT)
            for host in data["hosts"]:
                path = Path(temp) / host
                path.mkdir()
                (path / "origin.zip").write_bytes(b"unrelated")
            with self.assertRaisesRegex(ValueError, "artifact digest"):
                verify(data, Path(temp))


if __name__ == "__main__":
    unittest.main()
