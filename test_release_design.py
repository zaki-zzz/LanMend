from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from checks import release_design as d


class ReleaseDesignTests(unittest.TestCase):
    def test_shape(self):
        summary = d.design(d.load())
        self.assertEqual(summary["distinct_slices_and_copies"], 423)
        self.assertEqual(summary["predicted_missing_page_histogram"],
                         dict(zip("01234567", [10, 16, 14, 16, 6, 6, 0, 2])))
        self.assertEqual(d.isolated("0246"), list(range(7)))
        self.assertEqual(d.isolated("0145"), [])
        self.assertEqual(d.isolated("0347"), [0])
        self.assertEqual(d.isolated("1357"), list(range(7)))

    def test_damage_and_truncation(self):
        raw = bytes(d.SIZE)
        a, b = d.copies(raw, "0237").values()
        self.assertEqual(a.count(1), 4)
        self.assertEqual(b.count(1), 4)
        self.assertEqual(b[:65536], b"X" * 65536)
        self.assertEqual(len(b), (1 << 20) + 65536)
        for i in range(8):
            self.assertEqual(a[i * 4096 + 17], int(i in (0, 2, 3, 7)))
            self.assertEqual(b[65536 + i * 4096 + 17], int(i in (1, 4, 5, 6)))
        self.assertEqual(a[32768:], raw[32768:])

    def test_bad_archive_or_repeated_placement(self):
        with TemporaryDirectory() as tmp:
            (Path(tmp) / d.ASSETS["linux"][0]).write_bytes(bytes(d.SIZE))
            with self.assertRaises(ValueError):
                d.source(Path(tmp), "linux")
        fixtures = d.load()
        donors = fixtures["windows"]["donors"]
        donors["0123"] = donors["4567"]
        with self.assertRaises(ValueError):
            d.design(fixtures)
