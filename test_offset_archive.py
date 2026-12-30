import copy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from checks import offset_archive as archive


class OffsetArchiveTests(unittest.TestCase):
    def setUp(self):
        self.data = archive.read(Path(__file__).parent / "checks/offset-hosted.json")

    def test_measured_linux_rows(self):
        table = archive.verify(self.data)
        self.assertEqual(len(table), 6)
        self.assertEqual(table["complementary_ab"], [0, 0, 6354, 8192, 4096, 16384])
        self.assertEqual(table["identical_ba"], [16384, 16384, 6354, 8155, 4059, 16347])

    def test_reject_different_artifact(self):
        with TemporaryDirectory() as root:
            for name in self.data["hosts"]:
                (Path(root)/(name+".zip")).write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError, "archive digest"):
                archive.verify(self.data, Path(root))

    def test_reject_changed_receipts(self):
        for path, value in (
            (("hosts", "Windows", "builds", 0), "0"*64),
            (("hosts", "Linux", "files", "offsets.json"), "0"*64),
            (("hosts", "macOS", "builds", 1), "0"*64),
            (("rsync", "version"), "changed"),
            (("zsync", "cases", "shared_ba", "control"), 6355),
        ):
            with self.subTest(path=path):
                data = copy.deepcopy(self.data)
                row = data
                for key in path[:-1]:
                    row = row[key]
                row[path[-1]] = value
                with self.assertRaises(ValueError):
                    archive.verify(data)
