from copy import deepcopy
from pathlib import Path
import unittest

from checks import handoff_report as report
from checks.orphan_replay import read

HERE = Path(__file__).parent / "checks"


class HandoffTests(unittest.TestCase):
    def test_both_mac_architectures_run_the_same_checks(self):
        workflows = HERE.parent / ".github/workflows"
        runner = "github.event_name == 'workflow_dispatch' && 'macos-latest' || 'macos-26-intel'"
        for filename, scripts in (
            ("orphan.yml", ["orphan_receive.py", "orphan_replay.py", "orphan_trial.py"]),
            ("field.yml", ["compact_restart.py", "field_loopback.py", "field_pair.py"]),
        ):
            workflow = (workflows / filename).read_text(encoding="utf-8")
            self.assertIn(runner, workflow)
            self.assertIn("runs-on: ${{ matrix.os }}", workflow)
            self.assertNotIn("continue-on-error", workflow)
            for name in scripts:
                self.assertIn("checks/" + name, workflow)

    @classmethod
    def setUpClass(cls):
        cls.data = read(HERE / "orphan-hosted.json")
        cls.ref = read(HERE / "orphan-reference.json")
        cls.result = report.verify(cls.data, cls.ref)

    def test_measured_reordering(self):
        self.assertEqual(self.result["aligned_miss"], 8388608)
        self.assertEqual(self.result["fixed_payload"], 101030133)
        self.assertEqual(self.result["swapped_payload"], 101030133)
        self.assertEqual(self.result["fixed_rsync_literal"], 100747585)

    def test_reject_missing_or_repeated_hosts(self):
        for field in ("fixed", "receivers", "archives"):
            for op in ("drop", "repeat"):
                row = deepcopy(self.data)
                if op == "drop":
                    del row[field]["darwin"]
                else:
                    row[field]["darwin"] = row[field]["windows"]
                with self.subTest(field=field, op=op), self.assertRaises(ValueError):
                    report.verify(row, self.ref)

    def test_reject_unrelated_revision_or_build(self):
        for k, v in (("revision", "a"*40), ("run", self.ref["run"])):
            with self.assertRaises(ValueError):
                report.verify(dict(self.data, **{k: v}), self.ref)
        row = deepcopy(self.data)
        row["fixed"]["windows"]["receiver"]["binary_sha256"] = "0"*64
        with self.assertRaises(ValueError):
            report.verify(row, self.ref)

    def test_reordered_needs_its_own_digest(self):
        for k, v in (("aligned_miss", 0), ("output_sha256", "a"*64),
                     ("donor_sha256", self.ref["origin"]["donor_sha256"])):
            row = deepcopy(self.data)
            row["fixed"]["linux"]["swapped"][k] = v
            with self.subTest(field=k), self.assertRaises(ValueError):
                report.verify(row, self.ref)
