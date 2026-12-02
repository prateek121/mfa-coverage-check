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
