"""A malformed export or priority role must not become a clear review."""

import csv
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase


class IdentifierBoundaryTests(TestCase):
    def setUp(self) -> None:
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.approved = self.directory / "approved.csv"
        self.current = self.directory / "current.csv"
        self.fields = ("principal", "scope", "role")
        self.row = ["reviewer-01", "staging/payments", "reader"]
        self.write_export(self.approved, self.row)
        self.write_export(self.current, self.row)

    def write_export(self, path: Path, row: list[str]) -> None:
        with path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(self.fields)
            writer.writerow(row)

    def run_cli(self, *arguments: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-m", "access_review_diff", str(self.approved),
             str(self.current), *arguments],
            capture_output=True, text=True, encoding="utf-8", check=False,
            timeout=10,
        )

    def test_boundary_whitespace_in_either_export_is_rejected_without_a_report(self) -> None:
        for path in (self.approved, self.current):
            for index, field in enumerate(self.fields):
                for boundary in (" ", "\t", "\r", "\n", "\u00a0", "\u2028", "\u001c"):
                    for before in (True, False):
                        with self.subTest(export=path.name, field=field,
                                          boundary=repr(boundary), before=before):
                            row = self.row.copy()
                            row[index] = (boundary + row[index] if before
                                          else row[index] + boundary)
                            self.write_export(path, row)
                            result = self.run_cli()
                            self.assertEqual(result.returncode, 2)
                            self.assertEqual(result.stderr, "")
                            report = json.loads(result.stdout)
                            self.assertEqual(set(report), {"error"})
                            self.assertIn("invalid fields", report["error"])
                            self.assertNotIn(self.row[index], result.stdout)
            self.write_export(path, self.row)

    def test_priority_role_boundaries_are_rejected_without_echoing_the_value(self) -> None:
        for boundary in (" ", "\t", "\r", "\n", "\u00a0", "\u2028", "\u001c"):
            for before in (True, False):
                with self.subTest(boundary=repr(boundary), before=before):
                    role = boundary + "custom-admin" if before else "custom-admin" + boundary
                    result = self.run_cli("--privileged-role", role)
                    self.assertEqual(result.returncode, 2)
                    self.assertEqual(result.stdout, "")
                    self.assertIn("Use a role identifier", result.stderr)
                    self.assertNotIn("custom-admin", result.stderr)
