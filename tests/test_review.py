"""Cover approval drift, review priority, and incomplete exports."""

from dataclasses import asdict
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase, mock

from access_review_diff.review import Grant, ReviewInputError, compare, read_grants


class AccessReviewTests(TestCase):
    def setUp(self) -> None:
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.export = Path(temp.name) / "grants.csv"

    def write_rows(self, text: str) -> Path:
        self.export.write_text(text, encoding="utf-8")
        return self.export

    def test_fixture_prioritizes_an_unapproved_owner(self) -> None:
        approved = read_grants(Path("examples/approved.csv"), "Approved")
        current = read_grants(Path("examples/current.csv"), "Current")
        report = compare(approved, current)
        self.assertEqual(report.exit_code, 1)
        self.assertEqual(report.unapproved_privileged_grants, [
            Grant("builder-01", "staging/payments", "owner"),
        ])
        self.assertEqual(report.other_unapproved_grants, [
            Grant("triager-01", "staging/support", "viewer"),
        ])
        self.assertEqual(len(report.missing_approved_grants), 2)

    def test_column_order_and_file_row_order_do_not_affect_the_review(self) -> None:
        first = self.write_rows("principal,scope,role\na1,team,A\na2,team,B\n")
        approved = read_grants(first, "Approved")
        reordered = self.write_rows("scope,role,principal\nteam,B,a2\nteam,A,a1\n")
        report = compare(approved, read_grants(reordered, "Current"))
        self.assertEqual(report.exit_code, 0)

    def test_scope_changes_are_distinct_grants(self) -> None:
        before = Grant("analyst", "training", "reader")
        after = Grant("analyst", "finance", "reader")
        report = compare({before}, {after})
        self.assertEqual(report.other_unapproved_grants, [after])
        self.assertEqual(report.missing_approved_grants, [before])

    def test_review_can_prioritize_a_custom_role(self) -> None:
        grant = Grant("builder", "team", "Maintainer")
        self.assertEqual(
            compare(set(), {grant}, ("maintainer",)).unapproved_privileged_grants,
            [grant],
        )

    def test_missing_grant_alone_is_reported(self) -> None:
        grant = Grant("analyst", "training", "reader")
        report = compare({grant}, set())
        self.assertEqual(report.exit_code, 1)
        self.assertEqual(report.missing_approved_grants, [grant])

    def test_duplicate_grants_make_the_export_incomplete(self) -> None:
        path = self.write_rows("principal,scope,role\na1,team,reader\na1,team,reader\n")
        with self.assertRaisesRegex(ReviewInputError, "repeats a grant on line 3"):
            read_grants(path, "Current")

    def test_bad_rows_do_not_echo_input_values(self) -> None:
        path = self.write_rows("principal,scope,role\n=bad-identity,team,reader\n")
        with self.assertRaises(ReviewInputError) as error:
            read_grants(path, "Current")
        self.assertNotIn("bad-identity", str(error.exception))

    def test_oversized_export_stops_the_review(self) -> None:
        path = self.write_rows("principal,scope,role\na1,team,reader\n")
        with mock.patch("access_review_diff.review.MAX_BYTES", 12):
            with self.assertRaisesRegex(ReviewInputError, "byte limit"):
                read_grants(path, "Approved")

    def test_cli_returns_json_and_a_drift_exit_code(self) -> None:
        command = [
            sys.executable, "-m", "access_review_diff", "examples/approved.csv",
            "examples/current.csv",
        ]
        result = subprocess.run(command, text=True, capture_output=True, check=False)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stderr, "")
        self.assertEqual(
            json.loads(result.stdout),
            asdict(compare(
                read_grants(Path("examples/approved.csv"), "Approved"),
                read_grants(Path("examples/current.csv"), "Current"),
            )),
        )

    def test_cli_rejects_an_empty_priority_role(self) -> None:
        result = subprocess.run(
            [
                sys.executable, "-m", "access_review_diff", "examples/approved.csv",
                "examples/current.csv", "--privileged-role", " ",
            ],
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn("Use a role identifier", result.stderr)
