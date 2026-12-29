"""Synthetic checks of the Linux control harness. No rsync binary required."""
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from checks import join_rsync as trial


class JoinRsyncTests(unittest.TestCase):
    def test_read_stats(self):
        good = "Literal data: 4,096 bytes\nMatched data: 4190208 bytes\n"
        self.assertEqual(trial.counts(good), (4096, 4190208))
        self.assertEqual(trial.counts("Literal data: 0 bytes\nMatched data: 4,194,304 bytes"),
                         (0, trial.SIZE))
        for wrong in (good + good, good.replace("4,096", "40,96"),
                      good.replace("4190208", "4190209"), good.splitlines()[0]):
            with self.assertRaises(ValueError):
                trial.counts(wrong)

    def test_matrix_and_invocation_order(self):
        calls = []
        hashes = {
            "a": "63af6aaa111ac3db1820d4953b27991e3362a46a99c3caace74c5254df665ee4",
            "complementary": "874c047a1de06ac4fd7cbab67653c856ee8b38303b4602b90fad4d82176495e9",
            "shared": "d9009ca8bfc312c5a885da145a5042d914040a68bd586f112bcf3f0c0ea4f9dc",
        }
        hashes["identical"] = hashes["a"]

        def fake(*args):
            if args == ("--version",):
                return "rsync  version 9.9.9  protocol version 99\n"
            self.assertEqual(args[:3], ("--stats", "--no-whole-file", "--ignore-times"))
            self.assertEqual(args[-3], "--")
            src, dst = args[-2:]
            self.assertFalse(any(dst.iterdir()))
            dirs = [Path(arg.split("=", 1)[1]) for arg in args[3:-3]
                    if arg.startswith("--copy-dest=")]
            self.assertEqual(len(set(dirs)), 2)
            options = [x for x in args[3:-3] if x.startswith("--block-size=")]
            mode = options[0].split("=")[1] if options else "default"
            calls.append(([trial.digest(d / src.name) for d in dirs], mode))
            shutil.copyfile(src, dst / src.name)
            return "Literal data: 4,096 bytes\nMatched data: 4,190,208 bytes\n"

        with patch.object(trial.platform, "system", return_value="Linux"), \
                patch.object(trial, "rsync", side_effect=fake):
            report = trial.run()
        self.assertEqual(report["version"], "9.9.9")
        self.assertNotIn("sample.bin", json.dumps(report))
        self.assertEqual(len(report["cases"]), 6)
        expected = []
        for name in ("complementary", "shared", "identical"):
            ab = [hashes["a"], hashes[name]]
            for order, donors in (("ab", ab), ("ba", ab[::-1])):
                case = report["cases"][name + "_" + order]
                self.assertEqual(case["donors"], donors)
                self.assertEqual(case["after"], donors)
                self.assertEqual(set(case["runs"]), {"1024", "4096", "default"})
                for block in ("default", "4096", "1024"):
                    expected.append((donors, block))
                    self.assertEqual(case["runs"][block], dict(
                        literal=4096, matched=4190208, output_sha256=trial.SOURCE))
        self.assertCountEqual(calls, expected)

    def test_changed_inputs_or_output_rejected(self):
        with TemporaryDirectory() as temp:
            src, a, b = [Path(temp) / key / "item" for key in ("src", "a", "b")]
            for path in (src, a, b):
                path.parent.mkdir()
            raw = trial.shake_256(b"LanMend join v1").digest(trial.SIZE)
            src.write_bytes(raw)
            a.write_bytes(trial.damage(raw, 0))

            for corrupt in ("output", "second donor"):
                b.write_bytes(trial.damage(raw, 4))
                before = [trial.digest(a), trial.digest(b)]

                def fake(*args):
                    shutil.copyfile(a if corrupt == "output" else src, args[-1] / src.name)
                    if corrupt == "second donor":
                        shutil.copyfile(a, b)
                    return "Literal data: 4,096 bytes\nMatched data: 4,190,208 bytes\n"

                with patch.object(trial, "rsync", side_effect=fake):
                    with self.assertRaisesRegex(ValueError, "output differs or an input changed"):
                        trial.measure(src, (a, b), before, "default")


if __name__ == "__main__":
    unittest.main()
