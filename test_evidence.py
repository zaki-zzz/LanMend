import json
import unittest
from datetime import date, timedelta
from reproduce import ROOT, CLAIM, check_changes, compare, verify_record


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.record = json.loads((ROOT / CLAIM).read_bytes())
        self.day = date.fromisoformat(self.record["checked"])

    def test_dated_primary_source(self):
        verify_record(self.record, self.day, True)
        for delta in (-1, 31):
            with self.assertRaises(ValueError):
                verify_record(self.record, self.day + timedelta(days=delta), True)
        with self.assertRaises(ValueError):
            verify_record(dict(self.record, sources=[]), self.day)

    def test_missing_or_altered_evidence(self):
        for bad in ({}, {"../secrets": "0"*64}, {"SPEC.md": "0"*64}):
            with self.assertRaises(ValueError):
                verify_record(dict(self.record, inputs=bad), self.day)

    def test_no_unmeasured_superiority(self):
        expected = self.record["expected"]
        with self.assertRaises(ValueError):
            compare(self.record, dict(expected, baseline=999999))
        for val in (True, -1, 2, 3):
            x = dict(baseline=2, observed=val)
            with self.assertRaises(ValueError):
                compare(dict(expected=x), x)

    def test_feature_requires_comparison_spec_and_tests(self):
        files = {"feature.py", "SPEC.md", CLAIM, "proof_case.py", "test_feature.py"}
        check_changes(files)
        check_changes({"README.md"})
        for path in files - {"feature.py"}:
            with self.assertRaises(ValueError):
                check_changes(files - {path})

    def test_unmeasured_commit_is_blocked(self):
        import subprocess
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        from reproduce import check_diff
        with tempfile.TemporaryDirectory() as d:
            def git(*args):
                return subprocess.check_output(["git", "-c", "user.name=Fixture",
                       "-c", "user.email=test@example.invalid", "-c", "commit.gpgsign=false",
                       *args], cwd=d, text=True).strip()
            git("init", "-q")
            git("commit", "--allow-empty", "-qm", "base")
            base = git("rev-parse", "HEAD")
            (Path(d)/"feature.py").write_text("x = 42\n")
            git("add", "feature.py")
            git("commit", "-qm", "feat: undocumented change / 单文件断点接收与强退续传")
            with patch("reproduce.ROOT", Path(d)), self.assertRaisesRegex(ValueError, "SPEC.md"):
                check_diff(base)
