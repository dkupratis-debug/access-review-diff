"""Check the published example independently of the comparison code."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class PublishedExample(unittest.TestCase):
    def invoke(self, code, current):
        result = subprocess.run(
            [sys.executable, "-B", "-m", "access_review_diff", "examples/approved.csv", current],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )
        self.assertEqual(result.returncode, code)
        self.assertEqual(result.stderr, "")
        return json.loads(result.stdout)

    def test_equal_counts_with_different_grants(self):
        clean = self.invoke(0, "examples/approved.csv")
        self.assertEqual(list(clean.values()), [[], [], []])
        report = self.invoke(1, "examples/current.csv")
        self.assertEqual(report, json.loads((ROOT / "examples/report.json").read_bytes()))
        self.assertEqual(len(report["unapproved_privileged_grants"]), 1)
        self.assertEqual(len(report["missing_approved_grants"]), 2)

    def test_invalid_row_discards_the_entire_report(self):
        with tempfile.TemporaryDirectory() as temp:
            current = Path(temp) / "current.csv"
            current.write_text(
                "principal,scope,role\nreviewer,team,owner\nfictional-id,team,\n",
                encoding="utf-8",
            )
            report = self.invoke(2, current)
            self.assertNotIn("unapproved_privileged_grants", report)
            self.assertNotIn("fictional-id", json.dumps(report))
            self.assertNotIn("reviewer", json.dumps(report))
