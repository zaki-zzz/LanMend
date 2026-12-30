"""The table may contain losses. Reject misaligned evidence in either direction."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from checks import offset_report, offset_controls, join_rsync


def controls(cli):
    digest = cli["source_sha256"]
    r = dict(schema="lanmend-offset-rsync/1", os="linux", size=offset_report.SIZE,
             version="fixture", source_sha256=digest, cases={})
    z = dict(schema="lanmend-offset-zsync/1", page=4096, version="fixture",
             source_sha256=digest, cases={})
    for key, row in cli["new"]["cases"].items():
        if key.startswith("shifted_"):
            name = key[8:]
            inputs = dict(donors=row["donors"].copy(), after=row["after"].copy())
            runs = {b: dict(literal=1, matched=offset_report.SIZE-1, output_sha256=digest)
                    for b in ("default", "1024", "4096")}
            r["cases"][name] = dict(**inputs, runs=runs)
            z["cases"][name] = dict(donors=row["donors"].copy(), after=row["after"].copy(),
                                    output_sha256=digest, payload=0, requests=0, control=8000)
    return r, z


class ControlTests(unittest.TestCase):
    def test_allow_losses_and_ties(self):
        cli = offset_report.expected("4"*64, "5"*64)
        table = offset_controls.check(cli, *controls(cli))
        self.assertEqual(len(table), 6)
        self.assertEqual(table["identical_ba"], [16384, 0, 8000, 1, 1, 1])

    def test_mismatched_controls(self):
        cli = offset_report.expected("4"*64, "5"*64)
        for tool, path, value in (
            (0, ("runs", "1024", "matched"), 0),
            (0, ("runs", "4096", "literal"), True),
            (0, ("donors", 0), "0"*64),
            (1, ("after", 1), "0"*64),
            (1, ("requests",), 1),
            (1, ("control",), 0),
            (1, ("output_sha256",), "9"*64),
        ):
            with self.subTest(tool=tool, path=path):
                data = controls(cli)
                entry = data[tool]["cases"]["shared_ba"]
                for k in path[:-1]:
                    entry = entry[k]
                entry[path[-1]] = value
                with self.assertRaises(ValueError):
                    offset_controls.check(cli, *data)

    def test_shifted_length_applies_only_to_designated_donor(self):
        with TemporaryDirectory() as temp:
            a, b = Path(temp)/"a", Path(temp)/"b"
            n = offset_report.SIZE
            a.write_bytes(b"a"*n)
            b.write_bytes(b"X"*37+b"a"*n)
            with self.assertRaises(ValueError):
                join_rsync.digest(b)
            values = join_rsync.donor_hashes([a, b], [n, n+37])
            self.assertEqual(values[::-1], join_rsync.donor_hashes([b, a], [n+37, n]))
            with self.assertRaises(ValueError):
                join_rsync.donor_hashes([b, a], [n, n+37])
