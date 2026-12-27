"""Independent synthetic fixtures for the fixed 256 MiB field trial."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from checks.field_pair import verify


MIB = 1 << 20
CHECKER = Path(__file__).resolve().parent / "checks" / "field_pair.py"


def encode(obj):
    return json.dumps(obj).encode("utf-8")


def pair(keep=128, first=64, route="private-ip"):
    common = dict(Schema="lanmend-field/1", Run="c"*64, Version="0.1.0-beta.8", Route=route,
                  Sum="47b7e72e1dcc958d4c92fc644c7518abe064b2c468a140a01af688792f44eda5")
    reuse = dict(baseline=0, cut=0, resume=keep, salvage=keep+first+48)
    maps = (256 - reuse["salvage"]) * 36
    sender = dict(common, Role="sender", OS="windows", Arch="amd64", Phases={})
    receiver = dict(common, Role="receiver", OS="darwin", Arch="arm64", Phases={},
                    Copies=[first*MIB, 48*MIB], Checkpoint=keep*MIB, MapBytes=maps)
    for name, local in reuse.items():
        cut = name == "cut"
        received = (keep if cut else 256-local)*MIB
        sender["Phases"][name] = dict(Payload=received+(2*MIB if cut else 0),
                                      Manifests=4391, Maps=maps if name == "salvage" else 0,
                                      Cuts=1 if cut else 0)
        receiver["Phases"][name] = dict(Received=received, Reused=local*MIB,
                                        Verified=not cut, ElapsedMS=500)
    return sender, receiver


class FieldPairTests(unittest.TestCase):
    def test_cross_platform(self):
        report = verify(*map(encode, pair()))
        self.assertEqual(report["route"], "private-ip")
        self.assertEqual(report["checkpoint_bytes"], 128*MIB)
        self.assertEqual(report["resume_bytes"], 128*MIB)
        self.assertEqual(report["salvage_bytes"], 16*MIB)
        self.assertEqual(report["saved_bytes"], 112*MIB)
        self.assertEqual(report["map_bytes"], 576)
        self.assertEqual(report["interrupted_excess_bytes"], 2*MIB)
        self.assertIsNone(report["transport_overhead_bytes"])
        self.assertFalse(report["physical_hosts_verified"])
        self.assertNotIn("c"*64, str(report))

    def test_partial_checkpoint_including_non_prefix(self):
        for keep, first, expected in [(124, 64, 20), (124, 68, 16), (120, 72, 16),
                                      (120, 64, 24), (4, 72, 132), (4, 68, 136)]:
            with self.subTest(keep=keep, first=first):
                sender, receiver = pair(keep, first, "loopback")
                receiver.update(OS="linux")
                sender["Phases"]["cut"].update(Cuts=3, Payload=keep*MIB+2105102)
                report = verify(encode(sender), encode(receiver))
                self.assertEqual(report["salvage_bytes"], expected*MIB)
                self.assertEqual(report["interrupted_excess_bytes"], 2105102)
                self.assertEqual(report["route"], "loopback")

    def test_interrupted_writes_may_include_cancelled_blocks(self):
        sender, receiver = pair(124, 64)
        sender["Phases"]["cut"].update(Cuts=4, Payload=136*MIB)
        report = verify(encode(sender), encode(receiver))
        self.assertEqual(report["interrupted_excess_bytes"], 12*MIB)
        sender["Phases"]["cut"]["Payload"] += 1
        with self.assertRaises(ValueError):
            verify(encode(sender), encode(receiver))

    def test_invalid_top_level_or_phase(self):
        for side, phase, key, bad in [
            (0, None, "Run", ["b"*64, "C"*64, "a"*63, None]),
            (1, None, "Route", ["loopback", "wifi", []]),
            (0, None, "Version", ["0.1.0-beta.7", 8]),
            (1, None, "Schema", ["lanmend-field/2"]),
            (0, None, "Role", ["receiver"]),
            (0, None, "Arch", ["x86"]),
            (1, None, "OS", ["win32", {}]),
            (0, None, "Sum", ["0"*64]),
            (1, None, "Path", ["secret"]),
            (1, None, "Checkpoint", [True, 128.0*MIB, 128*MIB-1]),
            (1, None, "Copies", [[64*MIB], [True, 48*MIB], [68*MIB, 44*MIB],
                                 [64*MIB-1, 48*MIB+1], [48*MIB, 64*MIB], {}]),
            (1, None, "MapBytes", [577, 576.0]),
            (0, "baseline", "Cuts", [1, -1, False]),
            (0, "baseline", "Maps", [576, 0.0, "0"]),
            (0, "baseline", "Manifests", [4390, 4392]),
            (0, "cut", "Cuts", [0, 5, True]),
            (0, "cut", "Payload", [128*MIB, 130*MIB+1]),
            (0, "salvage", "Maps", [0, 575]),
            (0, "resume", "Payload", [128*MIB+1]),
            (1, "baseline", "Verified", [False, 1, "true"]),
            (1, "cut", "Verified", [True, 0, None]),
            (1, "cut", "Received", [127*MIB]),
            (1, "resume", "Reused", [0]),
            (1, "salvage", "Received", [16*MIB-1]),
            (1, "resume", "ElapsedMS", [None, -1, 1 << 63, float("nan"), float("inf")]),
            (1, "resume", "URL", ["secret"]),
        ]:
            for value in bad:
                with self.subTest(side=side, phase=phase, key=key, value=value):
                    docs = pair()
                    target = docs[side] if phase is None else docs[side]["Phases"][phase]
                    target[key] = value
                    with self.assertRaises(ValueError):
                        verify(*map(encode, docs))

    def test_consistent_but_impossible(self):
        for keep, first in [(0, 72), (129, 64), (127, 64), (128, 68), (124, 72),
                            (4, 64), (120, 76), (120, 71)]:
            with self.subTest(keep=keep, first=first), self.assertRaises(ValueError):
                verify(*map(encode, pair(keep, first)))
        sender, receiver = pair()
        sender["Phases"]["salvage"]["Maps"] = receiver["MapBytes"] = 575
        with self.assertRaises(ValueError):
            verify(encode(sender), encode(receiver))
        sender, receiver = pair()
        for phase in sender["Phases"].values():
            phase["Manifests"] += 1
        with self.assertRaises(ValueError):
            verify(encode(sender), encode(receiver))

    def test_reject_malformed_json_and_schema_drift(self):
        sender, receiver = pair()
        s, r = encode(sender), encode(receiver)
        for bad in [b"{}", b"[]", b"\xff", s + s, b"["*2000, b" "*16384 + s,
                    s.replace(b'"OS":', b'"OS":"windows","OS":'),
                    s.replace(b'"Maps":', b'"Maps":0,"Maps":', 1),
                    s.replace(b'"baseline"', b'"unknown"')]:
            with self.assertRaises(ValueError):
                verify(bad, r)
        with self.assertRaises(ValueError):
            verify(r, s)
        del receiver["Phases"]["cut"]["Reused"]
        with self.assertRaises(ValueError):
            verify(s, encode(receiver))

    def test_cli_discloses_no_untrusted_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = [Path(tmp)/name for name in ("secret-sender.json", "receiver.json")]
            cmd = [sys.executable, "-I", "-B", CHECKER, *paths]
            for path, doc in zip(paths, pair()):
                path.write_bytes(encode(doc))
            result = subprocess.run(cmd, capture_output=True, check=True)
            self.assertEqual(json.loads(result.stdout)["saved_bytes"], 112*MIB)
            paths[0].write_bytes(b'{"secret": "secret"}')
            for args in (cmd, cmd[:-1], [*cmd, "secret"]):
                result = subprocess.run(args, capture_output=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertNotIn(b"secret", result.stderr + result.stdout)
                self.assertNotIn(b"Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
