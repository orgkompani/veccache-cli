"""Unit tests for the veccache command line interface."""

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from veccache.cli import main


class CliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = str(Path(self.tmp.name) / "cache.db")

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def test_put_then_get(self):
        code, out, _ = self.run_cli("put", "alpha text", "--vector", "0.1,0.2", "--db", self.db)
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["dim"], 2)
        code, out, _ = self.run_cli("get", "alpha text", "--db", self.db)
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["vector"], [0.1, 0.2])

    def test_miss_exits_one(self):
        code, _, err = self.run_cli("get", "absent", "--db", self.db)
        self.assertEqual(code, 1)
        self.assertIn("miss", err)

    def test_stats_reports_entries(self):
        self.run_cli("put", "beta", "--vector", "1", "--db", self.db)
        code, out, _ = self.run_cli("stats", "--db", self.db)
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["entries"], 1)


if __name__ == "__main__":
    unittest.main()
