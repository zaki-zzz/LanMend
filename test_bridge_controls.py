"""Exercise receipt accounting without requiring Linux or either control binary."""
from copy import deepcopy
from pathlib import Path
import unittest

from checks import bridge_controls as controls


class BridgeControlsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cli = controls.read(Path(__file__).parent / "checks/bridge-win.json")
        cases = {}
        for t in cls.cli["targets"]:
            for c in t["cases"]:
                for order in ("ab", "ba"):
                    donors = [t["donor_a"], c["donor_b"]]
                    if order == "ba":
                        donors.reverse()
                    r = {b: dict(literal=123, matched=controls.SIZE-123, output_sha256=t["sha256"])
                         for b in ("default", "1024", "4096")}
                    z = dict(donors=donors.copy(), after=donors.copy(), output_sha256=t["sha256"],
                             payload=0, requests=0, control=9000)
                    cases[controls.key(t["n"], c["prefix"], c["kind"], order)] = dict(
                        donors=donors, zsync=z, rsync=r)
        cls.fake = dict(schema=1, rsync="3.2.7", zsync="0.6.2-0.3", cases=cases)

    def test_controls_for_both_orders(self):
        rows = controls.check(self.cli, self.fake)
        self.assertEqual(len(rows), 36)
        self.assertEqual(rows["6-65536-shared-ba"], [4096, 0, 9000, 123, 123, 123])
        self.assertEqual(rows["1-131073-plain-ab"][0], 16384)

    def test_rejects_inconsistent_results(self):
        for edit in (lambda d: d["donors"].reverse(),
                     lambda d: d["zsync"]["after"].reverse(),
                     lambda d: d["rsync"]["4096"].update(literal=0),
                     lambda d: d["rsync"]["1024"].update(output_sha256="0"*64),
                     lambda d: d["zsync"].update(requests=1),
                     lambda d: d["zsync"].update(control=True)):
            bad = deepcopy(self.fake)
            edit(bad["cases"]["5-65536-plain-ab"])
            with self.assertRaises(ValueError):
                controls.check(self.cli, bad)
