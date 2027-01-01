"""The fixture uses the original sample writer, independently of the verifier."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import runpy
import unittest
from unittest.mock import patch

from checks.restart_checks import grid, verify

BLOCK = 4 << 20
SIZE = 256 << 20
SAMPLE = "47b7e72e1dcc958d4c92fc644c7518abe064b2c468a140a01af688792f44eda5"


def original_hashes():
    # Capture the generator's output a block at a time without a 256 MiB test file.
    whole, buf, blocks = sha256(), bytearray(), {}
    damaged = {}

    def collect(data):
        whole.update(data)
        buf.extend(data)
        if len(buf) == BLOCK:
            key = str(len(blocks))
            blocks[key] = sha256(buf).hexdigest()
            buf[0] = 255
            damaged[key] = sha256(buf).hexdigest()
            buf.clear()
        return len(data)

    with patch.object(Path, "open") as output, patch("builtins.print"):
        output.return_value.__enter__.return_value.write.side_effect = collect
        runpy.run_path(str(Path(__file__).with_name("make_sample.py")), run_name="__main__")
    return whole.hexdigest(), blocks, damaged


def case(blocks, count):
    received = SIZE - count * BLOCK
    return {"blocks": blocks, "output_sha256": SAMPLE, "rx_bytes": received + received // 20,
            "receipt": {"Sum": SAMPLE, "Reused": count * BLOCK, "Received": SIZE - count * BLOCK}}


class RestartReportTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.digest, cls.blocks, cls.damaged = original_hashes()

    def setUp(self):
        saved = {str(i): self.blocks[str(i)] for i in range(16)}
        saved.update({"20": self.blocks["63"], "63": self.blocks["63"]})
        self.report = {
            "schema": "lanmend-vm/1",
            "binary_sha256": "b8efa54cef6bf345b7d1a39855c919d4c101013b250ef725771b146141232f09",
            "sample_sha256": SAMPLE, "progress": SIZE // 2, "carrier_lost": True,
            "boots": [f"{i:064x}" for i in range(8)],
            "fresh": case({}, 0), "resume": case(saved, 17),
            "damaged": case({**saved, "63": self.damaged["63"]}, 16),
        }

    def test_reuse_is_by_position_not_progress(self):
        self.assertEqual(self.digest, SAMPLE)
        self.assertEqual(len(set(self.blocks.values())), 64)
        for progress in (16 * BLOCK, 63 * BLOCK):
            self.report["progress"] = progress
            self.assertEqual(verify(self.report), {"fresh": SIZE, "resume": 47 * BLOCK,
                                                  "damaged": 48 * BLOCK})

    def test_complete_grid(self):
        rows = {}
        for target in (64, 128, 192):
            row = deepcopy(self.report)
            row["boots"] = [f"{target + i:064x}" for i in range(8)]
            row["progress"] = target << 20
            rows[str(target)] = row
        self.assertEqual(grid(rows), {key: verify(row) for key, row in rows.items()})
        with self.assertRaises(ValueError):
            grid({"128": rows["128"]})
        with self.assertRaises(ValueError):
            grid({**rows, "64": rows["192"]})
        rows["64"]["boots"][0] = rows["128"]["boots"][0]
        with self.assertRaises(ValueError):
            grid(rows)

    def test_interface_counter_boundaries(self):
        for name in ("fresh", "resume", "damaged"):
            row = self.report[name]
            low = row["receipt"]["Received"]
            high = low + low // 8 + (2 << 20)
            for rx in (low, high):
                row["rx_bytes"] = rx
                self.assertEqual(verify(self.report)[name], low)
            for rx in (low - 1, high + 1, float(low), True):
                row["rx_bytes"] = rx
                with self.subTest(name=name, rx=rx), self.assertRaises(ValueError):
                    verify(self.report)
            row["rx_bytes"] = high

    def test_full_retransfer_even_within_overhead_allowance(self):
        saved = {str(i): self.blocks[str(i)] for i in range(7)}
        self.report.update(resume=case(saved, 7),
                           damaged=case({**saved, "1": self.damaged["1"]}, 6))
        for name in ("resume", "damaged"):
            self.report[name]["rx_bytes"] = SIZE - 1
            verify(self.report)
            self.report[name]["rx_bytes"] = SIZE
            with self.subTest(name=name), self.assertRaises(ValueError):
                verify(self.report)
            self.report[name]["rx_bytes"] = SIZE - 1

    def test_disk_ahead_of_progress_but_resume_must_be_partial(self):
        for missing in ("0", "63"):
            saved = {k: v for k, v in self.blocks.items() if k != missing}
            self.report.update(resume=case(saved, 63),
                               damaged=case({**saved, "1": self.damaged["1"]}, 62))
            self.assertEqual(verify(self.report)["damaged"], 2 * BLOCK)
        self.report.update(resume=case(self.blocks, 64),
                           damaged=case({**self.blocks, "1": self.damaged["1"]}, 63))
        with self.assertRaises(ValueError):
            verify(self.report)

    def test_invalid_records(self):
        saved = self.report["resume"]["blocks"]
        for key, value in [
            ("schema", "other"), ("binary_sha256", SAMPLE), ("sample_sha256", None),
            ("carrier_lost", 1), ("boots", [SAMPLE] * 8), ("boots", [None] * 8),
            ("boots", self.report["boots"][:-1]), ("progress", SIZE),
            ("progress", 15 * BLOCK), ("progress", SIZE // 2 + 1), ("progress", float(BLOCK * 16)),
            ("fresh", case({"3": SAMPLE}, 0)), ("fresh.receipt.Reused", False),
            ("fresh.receipt.Received", float(SIZE)), ("resume.receipt.Sum", "0" * 64),
            ("resume.output_sha256", "1" * 64), ("resume", case(saved, 18)),
            ("resume", case({}, 0)), ("resume", case(self.blocks, 64)),
            ("resume.blocks", []), ("resume.blocks.00", SAMPLE), ("resume.blocks.64", SAMPLE),
            ("resume.blocks.3", "corrupt"), ("damaged.receipt", None),
            ("damaged.receipt.Received", SIZE),
            ("damaged", case({str(i): saved[str(i)] for i in range(16)}, 16)),
            ("damaged.blocks.63", SAMPLE), ("damaged.blocks.20", SAMPLE),
            ("damaged", case(saved, 17)), ("damaged.extra", True), ("unrecognized", 0),
        ]:
            with self.subTest(field=key), self.assertRaises(ValueError):
                row = deepcopy(self.report)
                fields = key.split(".")
                obj = row
                for field in fields[:-1]:
                    obj = obj[field]
                obj[fields[-1]] = value
                verify(row)


if __name__ == "__main__":
    unittest.main()
