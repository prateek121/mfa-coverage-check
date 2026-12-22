import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class CliTests(unittest.TestCase):
    def run_tool(self, *args):
        return subprocess.run([sys.executable, str(Path(__file__).with_name("tool.py")), *args],
                              capture_output=True, text=True)

    def input_file(self, data):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / "input"
        path.write_bytes(data)
        return str(path)

    def test_partial_coverage(self):
        import json
        result = self.run_tool(self.input_file(b"account,mfa_enrolled\nsecret,false\ntwo,True\n"))
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout), {"accounts": 2, "enrolled": 1, "unenrolled": 1})
        self.assertNotIn("secret", result.stdout)

    def test_complete_with_quoted_account(self):
        result = self.run_tool(self.input_file(b'mfa_enrolled,account\nTRUE,"a,b"\n'))
        self.assertEqual(result.returncode, 0)

    def test_invalid_exports(self):
        for body in [b"", b"one,maybe", b",true", b"one,true\none,false", b"one,true,extra"]:
            result = self.run_tool(self.input_file(b"account,mfa_enrolled\n" + body))
            self.assertEqual(result.returncode, 2)
        self.assertEqual(self.run_tool(self.input_file(b"account,status\none,true")).returncode, 2)

    def test_entra_registration_and_capability(self):
        import json
        data = b"IsMfaCapable,Id,IsMfaRegistered\nTrue,a,True\nFalse,private,True\n"
        result = self.run_tool("--entra-csv", self.input_file(data))
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout), {
            "accounts": 2, "registered": 2, "capable": 1,
            "registered_not_capable": 1, "unregistered": 0})
        self.assertNotIn("private", result.stdout + result.stderr)

    def test_entra_status_and_invalid_data(self):
        header = b"id,isMfaRegistered,isMfaCapable\n"
        for row, code in [(b"true,true", 0), (b"false,false", 1), (b"false,true", 2),
                          (b"true,", 2), (b"true,unknown", 2), (b"true,true\nprivate,true,true", 2)]:
            result = self.run_tool("--entra-csv", self.input_file(header + b"private," + row))
            self.assertEqual(result.returncode, code)
            self.assertNotIn("private", result.stdout + result.stderr)
            if code == 2:
                self.assertEqual(result.stdout, "")
        for data in [header, b"id,isMfaRegistered\na,true", b"id,Id,isMfaRegistered,isMfaCapable\na,b,true,true"]:
            self.assertEqual(self.run_tool("--entra-csv", self.input_file(data)).returncode, 2)

    def test_entra_roster(self):
        roster = self.input_file(b"Id\nprivate-b\nprivate-a\n")
        first = b"id,isMfaRegistered,isMfaCapable\nprivate-a,true,true\n"
        for tail, code in [(b"", 2), (b"private-c,true,true", 2),
                           (b"private-b,true,false", 1), (b"private-b,true,true", 0),
                           (b"private-b,true,true\nprivate-c,true,true", 2)]:
            with self.subTest(tail=tail):
                result = self.run_tool("--entra-csv", "--expected", roster, self.input_file(first + tail))
                self.assertEqual(result.returncode, code)
                self.assertNotIn("private", result.stdout + result.stderr)
                if code == 2:
                    self.assertEqual(result.stdout, "")
                    self.assertIn("expected roster", result.stderr)

    def test_generic_roster(self):
        data = self.input_file(b"account,mfa_enrolled\nprivate,true\n")
        for roster, code in [(b"account\nprivate", 0), (b"account\n", 2), (b"id\nprivate", 2),
                             (b"account\nprivate\nprivate", 2), (b"account\nprivate,extra", 2)]:
            result = self.run_tool(data, "--expected", self.input_file(roster))
            self.assertEqual(result.returncode, code)
            self.assertNotIn("private", result.stdout + result.stderr)
