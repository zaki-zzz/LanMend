"""Exercise the page comparison without a real CLI or rsync on Windows."""
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from checks import page_rsync as trial


VERSION = "rsync  version 3.2.7  protocol version 31\n"
BLOCK = 8
SOURCE = bytes(range(32 * BLOCK))
SOURCE += b"x"
SIZE = len(SOURCE)
FIXED = b"\x80" + SOURCE[1:8*BLOCK] + bytes(SIZE - 8*BLOCK)
SWAPPED = FIXED[:BLOCK] + FIXED[2*BLOCK:3*BLOCK] + FIXED[BLOCK:2*BLOCK] + FIXED[3*BLOCK:]


def digest(data):
    return sha256(data).hexdigest()


@contextmanager
def fixture():
    origin = dict(donor_sha256=digest(FIXED), prefixes=[BLOCK]*8 + [0]*25, damaged=0)
    prior = dict(source_sha256=digest(SOURCE), donor_sha256=digest(FIXED),
                 literal=SIZE-31, matched=31)
    reference = dict(origin=origin, rsync=prior)
    with (patch.object(trial.platform, "system", return_value="Linux"),
          patch.object(trial.control, "SIZE", SIZE),
          patch.object(trial.control, "SOURCE", digest(SOURCE)),
          patch.object(trial.control, "generate", side_effect=lambda p: p.write_bytes(SOURCE)),
          patch.object(trial.page_trial.live, "SIZE", SIZE),
          patch.object(trial.page_trial.replay, "BLOCK", BLOCK),
          patch.object(trial.page_trial.replay, "read", return_value=reference)):
        yield prior


class PageRsync(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.outputs = set()

    def rsync(self, *args):
        if args == ("--version",):
            return VERSION
        self.assertEqual(args[:3], ("--stats", "--no-whole-file", "--ignore-times"))
        self.assertEqual(args[-3], "--")
        self.assertTrue(args[-4].startswith("--copy-dest="))
        src, dst = args[-2:]
        donor = Path(args[-4].split("=", 1)[1]) / src.name
        case = donor.parent.name
        self.assertEqual(src.name, "donor.bin")
        self.assertNotEqual(src.parent, donor.parent)
        self.assertEqual(src.read_bytes(), SOURCE)
        self.assertEqual(donor.read_bytes(), {"fixed": FIXED, "swapped": SWAPPED}[case])
        self.assertEqual(list(donor.parent.iterdir()), [donor])
        self.assertNotIn(dst, self.outputs)
        self.outputs.add(dst)
        self.assertEqual(list(dst.iterdir()), [])
        (dst / src.name).write_bytes(SOURCE)
        self.calls.append((case, args[3:-4]))
        # Vary the synthetic report in both directions, independently of real rsync.
        matched = (31, 0, 32, 30, 29, 33)[len(self.calls) - 1]
        return f"Literal data: {SIZE - matched} bytes\nMatched data: {matched} bytes\n"

    def test_six_fresh_destinations_and_receipts(self):
        with fixture(), patch.object(trial.control, "rsync", side_effect=self.rsync):
            report = trial.run()
        self.assertEqual(self.calls, [(case, flags) for case in ("fixed", "swapped")
                                      for flags in ((), ("--block-size=4096",), ("--block-size=1024",))])
        self.assertEqual(set(report), {"schema", "os", "version", "source_sha256",
                                       "cases", "reference_match"})
        self.assertEqual(report["schema"], "lanmend-page-rsync/1")
        self.assertEqual(report["os"], "linux")
        self.assertEqual(report["version"], "3.2.7")
        self.assertTrue(report["reference_match"])
        self.assertEqual(report["source_sha256"], digest(SOURCE))
        self.assertEqual(set(report["cases"]), {"fixed", "swapped"})
        for case, data, values in (("fixed", FIXED, (31, 0, 32)), ("swapped", SWAPPED, (30, 29, 33))):
            row = report["cases"][case]
            self.assertEqual(row, dict(donor_sha256=digest(data), runs={
                option: dict(literal=SIZE - m, matched=m, output_sha256=digest(SOURCE),
                             after_sha256=digest(data))
                for option, m in zip(("default", "4096", "1024"), values, strict=True)
            }))

    def test_prior_difference_kept_and_exclusive_output(self):
        with TemporaryDirectory() as folder, fixture() as prior:
            path = Path(folder) / "results.json"
            prior.update(literal=SIZE - 1, matched=1)
            with (patch.object(trial.control, "rsync", side_effect=self.rsync),
                  redirect_stdout(StringIO()), redirect_stderr(StringIO())):
                trial.main(["--out", str(path)])
                before = path.read_bytes()
                with self.assertRaises(SystemExit):
                    trial.main(["--out", str(path)])
                self.assertEqual(before, path.read_bytes())
            report = json.loads(before)
            self.assertFalse(report["reference_match"])
            self.assertEqual(report["cases"]["fixed"]["runs"]["default"]["matched"], 31)
            self.assertEqual(len(self.calls), 6)

    def test_reject_mutation_and_bad_accounting(self):
        for change in ("source", "donor", "output", "counts"):
            def mutate(*args):
                log = self.rsync(*args)
                if args == ("--version",):
                    return log
                src, dst = args[-2:]
                donor = Path(args[-4].split("=", 1)[1]) / src.name
                if change == "counts":
                    return log + log
                target = {"source": src, "donor": donor, "output": dst / src.name}[change]
                target.write_bytes(b"!" * SIZE)
                return log
            with (self.subTest(change=change), fixture(),
                  patch.object(trial.control, "rsync", side_effect=mutate),
                  self.assertRaises(ValueError)):
                trial.run()

    def test_no_commands_for_wrong_host_or_parameters(self):
        with (patch.object(trial.platform, "system", return_value="Windows"),
              patch.object(trial.control, "rsync") as cmd):
            with self.assertRaises(ValueError):
                trial.run()
            for target, option in (("other", "default"), ("same", "2048")):
                with self.assertRaises(ValueError):
                    trial.measure(Path("src/same"), Path("seed") / target, "", option)
            cmd.assert_not_called()


if __name__ == "__main__":
    unittest.main()
