import json
from pathlib import Path
import plistlib
import unittest

from checks.build_desktop import EXES, numbers, plist, resource
from proof_case import desktop_identity


class DesktopIdentity(unittest.TestCase):
    def setUp(self):
        self.version = Path("VERSION").read_text(encoding="ascii").strip()
        self.proof = json.loads(Path("checks/identity-win.json").read_bytes())

    def test_native_targets(self):
        bundle = plistlib.loads(plist(self.version))
        self.assertEqual(bundle["CFBundleDisplayName"], "LanMend")
        self.assertEqual(bundle["CFBundleExecutable"], EXES["linux"])
        self.assertEqual(EXES["darwin"], "LanMend.app/Contents/MacOS/" + bundle["CFBundleExecutable"])
        self.assertEqual(bundle["CFBundleIdentifier"], "io.github.zaki-zzz.lanmend")
        self.assertEqual(bundle["NSBonjourServices"], ["_relayfile._tcp"])
        self.assertTrue(bundle["NSLocalNetworkUsageDescription"])
        self.assertEqual(bundle["CFBundleShortVersionString"], self.version.split("-")[0])
        self.assertEqual(bundle["CFBundleVersion"], self.version.split(".")[-1])
        self.assertIn('VALUE "OriginalFilename", "LanMend.exe', resource(self.version))
        self.assertIn("FILEVERSION " + ",".join(numbers(self.version)), resource(self.version))
        self.assertEqual(EXES["win32"], "LanMend.exe")

    def test_bad_versions(self):
        for version in ["1.2.3-beta.0", "1.0.0-beta.65536", "00.1.0-beta.8", '1.2.3-beta.2"']:
            with self.assertRaises(ValueError):
                resource(version)

    def test_would_reject_a_rename_without_resources(self):
        self.assertEqual(desktop_identity(self.proof)["missing_fields"], [4, 0])
        self.proof["executables"][1]["fields"]["OriginalFilename"] = "Relay.exe"
        with self.assertRaises(ValueError):
            desktop_identity(self.proof)

    def test_would_reject_different_binary_or_changed_recovery(self):
        for mutate in ("receiver", "counter", "output"):
            sample = json.loads(json.dumps(self.proof))
            if mutate == "receiver":
                sample["default"]["receiver_sha256"] = "0" * 64
            elif mutate == "counter":
                sample["updated"]["rows"][1]["reused"] += 1
            else:
                sample["updated"]["rows"][2]["sha256"] = "0" * 64
            with self.assertRaises(ValueError):
                desktop_identity(sample)
