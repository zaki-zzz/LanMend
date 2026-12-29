"""Negative controls for portable compact recovery."""
import copy
from pathlib import Path
import unittest

from checks import orphan_replay as replay


class OrphanReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        record = replay.read(Path(__file__).parent / "checks/orphan-win.json")
        cls.o, cls.r = record["origin"], record["windows"]
        cls.totals = replay.verify(cls.o, {"windows": cls.r})

    def test_unregistered_write_and_bit_flip(self):
        self.assertEqual(self.totals["registered"], 8 * replay.BLOCK)
        self.assertEqual(sum(self.o["prefixes"]), 9 * replay.BLOCK)
        self.assertEqual(self.totals["intact_after_flip"], 8 * replay.BLOCK)
        self.assertEqual(self.totals["subblock_reuse"], replay.BLOCK - 301300)
        self.assertEqual(self.totals["received"], 96835829)

    def test_misreported_inventory(self):
        for k, v in (("prefixes", self.o["prefixes"][:8] + [0] * 25),
                     ("prefixes", [True] * 33), ("committed", list(range(7)) + [6]),
                     ("committed", list(range(7)) + [20]), ("progress", 1),
                     ("damaged", False), ("damaged", 2), ("size", float(replay.SIZE)),
                     ("stage_sha256", self.o["donor_sha256"]), ("os", "other"),
                     ("donor_sha256", "c" * 64), ("path", "unwanted")):
            with self.subTest(field=k), self.assertRaises(ValueError):
                replay.origin(dict(self.o, **{k: v}))

    def test_cross_run_and_incorrect_negative_controls(self):
        for k, v in (("donor_sha256", self.o["stage_sha256"]), ("after_sha256", "a"*64),
                     ("short_cap", self.r["short_cap"] + 1), ("refused", 1),
                     ("zero_plan", self.r["plan"]), ("zero_actual", self.r["actual"]),
                     ("zero_sha256", "f"*64), ("invitation", "unwanted"),
                     ("control", self.r["actual"]), ("control_sha256", "f"*64),
                     ("output_sha256", "a"*64), ("os", "linux")):
            with self.subTest(field=k), self.assertRaises(ValueError):
                replay.verify(self.o, {"windows": dict(self.r, **{k: v})})

    def test_consistent_quote_and_receipt_can_both_be_wrong(self):
        r = copy.deepcopy(self.r)
        for k in ("plan", "actual"):
            r[k]["Reused"] -= 1
            r[k]["Received"] += 1
        r["plan"]["Copies"][0] -= 1
        r["short_cap"] += 1
        with self.assertRaises(ValueError):
            replay.verify(self.o, {"windows": r})
        for k, v in (("Checkpoint", False), ("Copies", [0]), ("MapBytes", 36)):
            with self.subTest(field=k), self.assertRaises(ValueError):
                replay.verify(self.o, {"windows": dict(self.r, plan=dict(self.r["plan"], **{k: v}))})

    def test_duplicate_keys_and_missing_hosts(self):
        with self.assertRaises(ValueError):
            replay.unique([("received", 0), ("received", 1)])
        with self.assertRaises(ValueError):
            replay.verify(self.o, {})

    def test_archived_rsync_and_seed_must_agree(self):
        row = replay.read(Path(__file__).parent / "checks/orphan-reference.json")
        totals = replay.reference(row)
        self.assertEqual(totals["received"] - totals["rsync_literal"], 282548)
        for change in ({"run": 1}, {"origin": self.o}, {"rsync": None}, {"archives": {}},
                       {"rsync": dict(row["rsync"], matched=row["rsync"]["matched"]+1)},
                       {"rsync": dict(row["rsync"], after_sha256="0"*64)}):
            with self.subTest(field=next(iter(change))), self.assertRaises(ValueError):
                replay.reference(dict(row, **change))

    def test_short_writes_and_order(self):
        data = [0] * 33
        for i in range(1, 9):
            data[i] = replay.BLOCK
        data[0] = 65536
        data[32] = replay.TAIL
        before, after, whole, partial, maps, _ = replay.reconstruct(tuple(data), 1)
        self.assertNotEqual(before, after)
        self.assertEqual(whole, 7 * replay.BLOCK + replay.TAIL)
        self.assertLess(partial, replay.BLOCK)
        self.assertGreater(maps, 0)

    def test_cut_lengths_at_boundaries(self):
        for length in (1, 65536, 65537, 1 << 20, (1 << 20) + 1):
            ends = list(replay.cuts(bytes(length), [1]*256))
            self.assertEqual(sum(b-a for a, b in ends), length)
            self.assertEqual(ends[0][1], min(length, 1 << 20))
        self.assertEqual(list(replay.cuts(bytes(65538), [0]*256)), [(0, 65537), (65537, 65538)])
