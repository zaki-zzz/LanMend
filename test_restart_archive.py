"""Regression checks for the published observations, distinct from live runs."""
from hashlib import sha256
import json
from pathlib import Path
import unittest

from checks.restart_checks import grid, verify

DIR = Path(__file__).resolve().parent / "checks"
MIB = 1 << 20


class RestartArchiveTest(unittest.TestCase):
    def test_empty_block_does_not_count(self):
        pilot = json.loads((DIR / "restart-pilot.json").read_bytes())
        self.assertEqual(verify(pilot)["resume"], 192 * MIB)
        blocks = pilot["resume"]["blocks"]
        self.assertEqual(len(blocks), 17)
        self.assertEqual(blocks["16"], sha256(b"").hexdigest())
        pilot["resume"]["receipt"].update(Reused=68*MIB, Received=188*MIB)
        with self.assertRaisesRegex(ValueError, "saved payload"):
            verify(pilot)

    def test_recorded_grid_and_negative_control(self):
        rows = json.loads((DIR / "restart-guest.json").read_bytes())
        counts = grid(rows)
        self.assertEqual([counts[t]["resume"]//MIB for t in ("64","128","192")], [192,128,64])
        rows["128"]["resume"]["rx_bytes"] = rows["128"]["fresh"]["rx_bytes"]
        with self.assertRaisesRegex(ValueError, "guest receive counter"):
            grid(rows)
