from copy import deepcopy
import unittest

from checks.compact_replay import BLOCK, LARGE, MIB, hosted, scale, volume
from proof_case import read


class CaptureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = read("compact-hosted.json")
        cls.large = read("compact-scale.json")

    def test_two_independent_runs_and_control_failure(self):
        results = hosted(self.rows)
        self.assertEqual(len(results), 2)
        for item in results.values():
            self.assertEqual(item["quota"]["old"], "ENOSPC")
            self.assertEqual(item["quota"]["limit"], 132 * MIB)
            for host in ["Linux", "macOS", "Windows"]:
                self.assertEqual(item[host][0], BLOCK)
        self.assertEqual(results["17dc8795"]["macOS"][2], 20 * MIB)

    def test_interrupted_volume_does_not_imply_committed_progress(self):
        raw = self.rows[0]["checks"]["compact-linux"]["receipts"]["compact.json"]
        for key, val in [
            ("paused_allocated_bytes", BLOCK),
            ("output_sha256", "f" * 64),
            ("published", 1),
            ("leftover_bytes", 1),
        ]:
            item = deepcopy(raw)
            item["compact"][key] = val
            with self.subTest(key=key), self.assertRaises(ValueError):
                volume(item)
        for key in ["published", "error"]:
            item = deepcopy(raw)
            item["ordinary"][key] = True
            with self.assertRaises(ValueError):
                volume(item)

    def test_cannot_mix_executables_or_platforms(self):
        for key in ("binary_sha256", "os"):
            altered = deepcopy(self.rows)
            item = altered[0]["checks"]["compact-restart-Linux"]["receipts"][
                "compact-restart.json"
            ]
            item[key] = "0" * 64 if key == "binary_sha256" else "windows"
            with self.assertRaises(ValueError):
                hosted(altered)
        with self.assertRaises(ValueError):
            hosted([self.rows[0]] * 2)

    def test_real_scale_accounting(self):
        s = scale(self.large)
        self.assertEqual(s["registered"], s["reused"] + BLOCK)
        self.assertEqual(s["reused"] + s["fetched"], LARGE)
        self.assertLess(s["at_stop"], s["at_finish"])
        for key, val in [
            ("sparse", False),
            ("corrupted", -1),
            ("same_file", False),
            ("committed", [0] * 512),
            ("final_allocation", BLOCK),
            ("paused_allocation", LARGE),
            ("size", LARGE - 65537),
        ]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                scale(dict(self.large, **{key: val}))
        item = deepcopy(self.large)
        item["receipt"]["Reused"] += BLOCK
        item["receipt"]["Received"] -= BLOCK
        with self.assertRaises(ValueError):
            scale(item)
