"""Quarterly review integration tests using only synthetic public inputs."""
import json
import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parent
EXAMPLE = ROOT / "examples" / "quarterly"


def review(*args, stdin=""):
    return subprocess.run([sys.executable, str(ROOT / "tool.py"), *args],
                          input=stdin, capture_output=True, text=True, timeout=10)


class QuarterlyReview(unittest.TestCase):
    def test_fixture_and_pipeline_agree(self):
        args = [EXAMPLE / "accounts.csv", "--expected", EXAMPLE / "roster.csv", "--access-diff"]
        grants = EXAMPLE / "grants.json"
        for result in (review(*args, grants), review(*args, "-", stdin=grants.read_text())):
            self.assertEqual(result.returncode, 1)
            self.assertEqual(result.stderr, "")
            self.assertEqual(json.loads(result.stdout), {
                "accounts": 2, "enrolled": 1, "unenrolled": 1,
                "grants_added": 1, "grants_removed": 0,
                "grant_recipients": 1, "recipients_with_mfa_gap": 1})

    def test_entra_uses_capability_and_counts_each_recipient_once(self):
        diff = {"added": [["example-b", "private"], ["example-b", "reader"]],
                "removed": [["former", "writer"]]}
        result = review("--entra-csv", ROOT / "examples/entra.csv",
                        "--expected", ROOT / "examples/roster.csv", "--access-diff", "-",
                        stdin=json.dumps(diff))
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout), {
            "accounts": 2, "registered": 2, "capable": 1, "registered_not_capable": 1,
            "unregistered": 0, "grants_added": 2, "grants_removed": 1,
            "grant_recipients": 1, "recipients_with_mfa_gap": 1})

    def test_invalid_change_data_yields_no_report(self):
        for text in ("", "null", "{}", '{"added":1,"removed":0}',
                     '{"added":[["private","writer"]],"removed":[]}',
                     '{"added":[["lee","private"],["lee","private"]],"removed":[]}',
                     '{"added":[["lee","private"]],"removed":[["lee","private"]]}',
                     '{"added":[["lee",null]],"removed":[]}',
                     '{"added":[],"removed":[],"added":[]}', '{"added":[],"removed":[["","a"]]}'):
            result = review(EXAMPLE / "accounts.csv", "--expected", EXAMPLE / "roster.csv",
                            "--access-diff", "-", stdin=text)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, "")
            self.assertNotIn("private", result.stderr)

    def test_roster_required_and_must_match(self):
        for roster in ([], ["--expected", EXAMPLE / "incomplete-roster.csv"]):
            result = review(EXAMPLE / "accounts.csv", *roster, "--access-diff", EXAMPLE / "grants.json")
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, "")
            self.assertNotIn("lee", result.stderr)

    def test_full_enrollment_still_requires_review_for_role_changes(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            dataset = Path(folder) / "accounts.csv"
            dataset.write_text("account,mfa_enrolled\nsam,true\nlee,true\n")
            for added, removed, code in [([], [], 0), ([["lee", "reader"]], [], 1),
                                         ([], [["former", "reader"]], 1)]:
                result = review(dataset, "--expected", EXAMPLE / "roster.csv", "--access-diff", "-",
                                stdin=json.dumps({"added": added, "removed": removed}))
                self.assertEqual(result.returncode, code)
                self.assertEqual(json.loads(result.stdout)["recipients_with_mfa_gap"], 0)
