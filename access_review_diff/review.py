"""Bounded CSV loading and deterministic comparison of access grants."""

from collections.abc import Iterable
import csv
from dataclasses import dataclass
import io
from pathlib import Path
import re

FIELDS = ("principal", "scope", "role")
DEFAULT_PRIVILEGED = ("admin", "owner")
MAX_BYTES = 512 * 1024
MAX_ROWS = 4_000
IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9@._:/-]{0,119}")


class ReviewInputError(ValueError):
    """An export could not be reviewed completely."""


@dataclass(frozen=True, order=True)
class Grant:
    principal: str
    scope: str
    role: str


@dataclass(frozen=True)
class Review:
    unapproved_privileged_grants: list[Grant]
    other_unapproved_grants: list[Grant]
    missing_approved_grants: list[Grant]

    @property
    def exit_code(self) -> int:
        return int(bool(
            self.unapproved_privileged_grants
            or self.other_unapproved_grants
            or self.missing_approved_grants
        ))


def read_grants(path: Path, label: str) -> set[Grant]:
    """Read one explicitly selected UTF-8 CSV without echoing invalid rows."""
    try:
        if path.is_symlink() or path.is_junction() or not path.is_file():
            raise ReviewInputError(f"{label} export must be a regular file.")
        with path.open("rb") as source:
            raw = source.read(MAX_BYTES + 1)
    except OSError as error:
        raise ReviewInputError(f"{label} export could not be read.") from error

    if len(raw) > MAX_BYTES:
        raise ReviewInputError(f"{label} export exceeds the byte limit.")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise ReviewInputError(f"{label} export must be UTF-8.") from error

    reader = csv.reader(io.StringIO(text, newline=""), strict=True)
    grants: set[Grant] = set()
    try:
        header = next(reader, [])
        if len(header) != len(FIELDS) or set(header) != set(FIELDS):
            raise ReviewInputError(f"{label} export must have principal, scope, and role columns.")
        positions = tuple(header.index(field) for field in FIELDS)
        for count, row in enumerate(reader, start=1):
            if count > MAX_ROWS:
                raise ReviewInputError(f"{label} export exceeds the row limit.")
            row_number = reader.line_num
            values = [value.strip() for value in row]
            if len(values) != len(FIELDS) or any(
                not IDENTIFIER.fullmatch(value) for value in values
            ):
                raise ReviewInputError(f"{label} export has invalid fields on line {row_number}.")
            principal, scope, role = (values[position] for position in positions)
            grant = Grant(principal, scope, role)
            if grant in grants:
                raise ReviewInputError(f"{label} export repeats a grant on line {row_number}.")
            grants.add(grant)
    except csv.Error as error:
        raise ReviewInputError(
            f"{label} export has malformed CSV near line {reader.line_num}."
        ) from error
    return grants


def compare(
    approved: set[Grant],
    current: set[Grant],
    privileged_roles: Iterable[str] = DEFAULT_PRIVILEGED,
) -> Review:
    """Prioritize new privileged grants and keep removals visible."""
    priority = {role.casefold() for role in privileged_roles}
    unapproved = sorted(current - approved)
    return Review(
        unapproved_privileged_grants=[
            grant for grant in unapproved if grant.role.casefold() in priority
        ],
        other_unapproved_grants=[
            grant for grant in unapproved if grant.role.casefold() not in priority
        ],
        missing_approved_grants=sorted(approved - current),
    )
