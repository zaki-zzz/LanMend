"""Same-donor rsync accounting, including a real equal-size/mtime comparison."""
import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from checks import orphan_rsync as control


STATS = "Literal data: 100,728,833 bytes\nMatched data: 33,554,432 bytes\n"
VERSION = "rsync  version 3.2.7  protocol version 31\n"


class OrphanRsync(unittest.TestCase):
    def test_accounting(self):
        self.assertEqual(control.counts(STATS), (100728833, 33554432))
        no_match = f"Literal data: {control.SIZE} bytes\nMatched data: 0 bytes"
        self.assertEqual(control.counts(no_match), (control.SIZE, 0))
        for bad in (STATS + STATS, STATS.splitlines()[0], STATS.replace("833", "832"),
                    STATS.replace("100,", "10,0,"), STATS.replace("bytes", "KiB")):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                control.counts(bad)

    def test_bad_donor(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "donor.bin").write_bytes(b"truncated")
            with patch.object(control, "rsync") as cmd, self.assertRaises(ValueError):
                control.run(root)
            cmd.assert_not_called()

    def test_receipt(self):
        donor = "a" * 64
        with (TemporaryDirectory() as temp, patch.object(control, "generate"),
              patch.object(control, "digest", side_effect=[donor, control.SOURCE, donor]),
              patch.object(control, "rsync", side_effect=[VERSION, STATS]) as cmd):
            result = control.run(Path(temp))
            self.assertEqual(result, dict(schema="lanmend-orphan-rsync/1", version="3.2.7",
                                          source_sha256=control.SOURCE, donor_sha256=donor,
                                          after_sha256=donor, output_sha256=control.SOURCE,
                                          literal=100728833, matched=33554432))
            self.assertIn("--copy-dest=" + str(Path(temp).resolve()), cmd.call_args.args)
            self.assertIn("--ignore-times", cmd.call_args.args)
            self.assertIn("--no-whole-file", cmd.call_args.args)

    def test_reconstruction_and_donor_integrity(self):
        for output, after in (("b" * 64, "a" * 64), (control.SOURCE, "c" * 64)):
            with self.subTest(output=output, after=after), TemporaryDirectory() as temp:
                with (patch.object(control, "generate"),
                      patch.object(control, "digest", side_effect=["a" * 64, output, after]),
                      patch.object(control, "rsync", side_effect=[VERSION, STATS]),
                      self.assertRaisesRegex(ValueError, "reconstruction failed")):
                    control.run(Path(temp))

    @unittest.skipUnless(sys.platform == "linux" and shutil.which("rsync"), "Linux rsync required")
    def test_real_equal_size_and_time(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            donor = root / "donor.bin"
            control.generate(donor)
            with donor.open("r+b") as f:
                first = f.read(1)
                f.seek(0)
                f.write(bytes([first[0] ^ 128]))
            generate = control.generate

            def same_time(path):
                generate(path)
                stamp = donor.stat().st_mtime_ns
                os.utime(path, ns=(stamp, stamp))

            with patch.object(control, "generate", same_time):
                result = control.run(root)
            self.assertEqual(result["output_sha256"], control.SOURCE)
            self.assertEqual(result["donor_sha256"], result["after_sha256"])
            self.assertGreater(result["literal"], 0)
            self.assertGreater(result["matched"], 0)
