"""Synthetic compact evidence and isolated disk checks. No transfers here."""
from contextlib import closing
import hashlib
from pathlib import Path
import sqlite3
import tempfile
import unittest

from checks.compact_restart import check, committed, corrupt


BLOCK = 4194304
TAIL = 65537
SOURCE = "c3dad87ede0af826742f05e90c2fac413c1f8f8c3322285f16353de3edfacbed"


def sample(damage=2):
    saved = []
    for i in (2, 4, 32):
        original = bytearray([1 + i]) * (TAIL if i == 32 else BLOCK)
        before = hashlib.sha256(original).hexdigest()
        if damage == i:
            original[0] ^= 0x80
        saved.append([i, before, hashlib.sha256(original).hexdigest()])
    intact = 2 * BLOCK if damage == 32 else BLOCK + TAIL
    return dict(schema="lanmend-compact-restart/1", os="linux", binary_sha256="e"*64,
                source_sha256=SOURCE, size=134283265, progress=2*BLOCK, committed=saved,
                damaged=damage, fresh_invitation=True, output_sha256=SOURCE,
                receipt=dict(Sum=SOURCE, Received=134283265-intact, Reused=intact),
                leftover_files=0, leftover_blocks=0)


class CompactRestartTest(unittest.TestCase):
    def test_out_of_order_commits_and_short_tail(self):
        self.assertEqual(check(sample()), dict(committed_bytes=2*BLOCK+TAIL,
                         damaged_bytes=BLOCK, reused_bytes=BLOCK+TAIL, received_bytes=31*BLOCK))
        self.assertEqual(check(sample(32)), dict(committed_bytes=2*BLOCK+TAIL,
                         damaged_bytes=TAIL, reused_bytes=2*BLOCK, received_bytes=30*BLOCK+TAIL))

    def test_reject_bad_identity_or_cleanup(self):
        record = sample()
        for k, v in (("binary_sha256", "x"*64), ("output_sha256", "0"*64),
                     ("source_sha256", "0"*64), ("fresh_invitation", 1),
                     ("leftover_files", 1), ("leftover_blocks", 1), ("leftover_blocks", False),
                     ("progress", BLOCK), ("progress", 3*BLOCK), ("progress", 2*BLOCK+1),
                     ("size", 134283265.0), ("path", "extra"), ("damaged", 3)):
            with self.subTest(field=k, value=v), self.assertRaises(ValueError):
                check(dict(record, **{k: v}))

    def test_reject_duplicate_range_wrong_hash_or_double_damage(self):
        for pos, field, value in ((0, 0, True), (1, 0, 2), (2, 0, 33),
                                  (0, 1, "c"*64), (0, 2, "d"*64), (1, 2, "a"*64)):
            with self.subTest(pos=pos, field=field), self.assertRaises(ValueError):
                record = sample()
                record["committed"][pos][field] = value
                check(record)

    def test_total_alone_is_insufficient(self):
        record = sample()
        receipt = record["receipt"]
        for change in (dict(Received=30*BLOCK, Reused=2*BLOCK+TAIL),
                       dict(Received=float(receipt["Received"])),
                       dict(Sum="d"*64), dict(invitation="extra")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                check(dict(record, receipt=dict(receipt, **change)))

    def test_ledger_and_single_bit_mutation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            db, file = root / "tasks.db", root / "saved"
            with closing(sqlite3.connect(db)) as con:
                con.execute("CREATE TABLE compact_blocks (nonce TEXT, idx INTEGER)")
                con.executemany("INSERT INTO compact_blocks VALUES ('a', ?)", [(1,), (0,)])
                con.commit()
            indices = committed(db)
            self.assertEqual(indices, [0, 1])
            file.write_bytes(b"x"*BLOCK + b"y"*BLOCK)
            before = file.read_bytes()
            rows = corrupt(file, indices)
            self.assertNotEqual(rows[0][1], rows[0][2])
            self.assertEqual(rows[1][1], rows[1][2])
            self.assertEqual(file.read_bytes(), b"\xf8" + before[1:])


if __name__ == "__main__":
    unittest.main()
