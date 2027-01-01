"""Check the live kit's failure paths without a Go installation."""
import copy
import io
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

from checks.fine_demo import KIT, console, executable, expected, host


class TestFineDemo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reference = json.loads(Path("checks/bridge-win.json").read_bytes())

    def test_redirected_windows_log(self):
        buffer = io.BytesIO()
        with io.TextIOWrapper(buffer, encoding="cp1252") as stream:
            console(stream)
            print("4/4 同机回环", file=stream, flush=True)
            self.assertEqual(buffer.getvalue().decode("utf-8").strip(), "4/4 同机回环")

    def test_measurements_and_budget(self):
        rows = expected(self.reference)
        self.assertEqual([v["receipt"][0] for v in rows.values()], [0, 4096, 0, 16384])
        self.assertEqual([v["receipt"][4] for v in rows.values()], [None, 4095, None, 16383])
        self.assertEqual(len(set(v["donors"][1] for v in rows.values())), 4)

    def test_refuse_deceptive_reference(self):
        for i in range(6):
            data = copy.deepcopy(self.reference)
            data["targets"][0]["cases"][4]["ab"][1][i] = "changed"
            with self.assertRaises(ValueError):
                expected(data)
        for header in (131072, 131073):
            data = copy.deepcopy(self.reference)
            cases = data["targets"][0]["cases"]
            cases[:] = [c for c in cases if c["prefix"] != header]
            with self.assertRaises(ValueError):
                expected(data)

    def test_kit_identity_before_launch(self):
        system, arch = host()
        with TemporaryDirectory() as folder:
            root = Path(folder)
            exe = root / ("lanmend-fine.exe" if sys.platform == "win32" else "lanmend-fine")
            build = dict(kit=KIT, source="1" * 40, os=system, arch=arch,
                         sha256=sha256(b"hello").hexdigest())
            with self.assertRaises(ValueError):
                executable(root, build)
            exe.write_bytes(b"hello")
            self.assertEqual(executable(root, build), exe)
            for field in build:
                with self.assertRaises(ValueError, msg=field):
                    executable(root, {**build, field: "wrong"})
            exe.write_bytes(b"other")
            with self.assertRaisesRegex(ValueError, "digest"):
                executable(root, build)
