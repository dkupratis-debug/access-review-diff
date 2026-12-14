"""Command-line entry point for an offline access review."""

import argparse
from dataclasses import asdict
import json
from pathlib import Path

from access_review_diff.review import (
    DEFAULT_PRIVILEGED,
    IDENTIFIER,
    ReviewInputError,
    compare,
    read_grants,
)


def _privileged_role(value: str) -> str:
    role = value.strip()
    if not IDENTIFIER.fullmatch(role):
        raise argparse.ArgumentTypeError("Use a role identifier such as owner.")
    return role


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Compare two local access exports for unapproved and missing grants."
    )
    parser.add_argument("approved", type=Path, help="CSV of approved grants")
    parser.add_argument("current", type=Path, help="CSV of current grants")
    parser.add_argument(
        "--privileged-role",
        action="append",
        type=_privileged_role,
        metavar="ROLE",
        help="Role to highlight first. Repeat to replace the default admin and owner roles.",
    )
    args = parser.parse_args()

    try:
        approved = read_grants(args.approved, "Approved")
        current = read_grants(args.current, "Current")
    except ReviewInputError as error:
        print(json.dumps({"error": str(error)}))
        return 2

    report = compare(approved, current, args.privileged_role or DEFAULT_PRIVILEGED)
    print(json.dumps(asdict(report), indent=2))
    return report.exit_code


if __name__ == "__main__":
    raise SystemExit(main())
