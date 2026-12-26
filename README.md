# Access Review Diff

[![CI](https://github.com/dkupratis-debug/access-review-diff/actions/workflows/ci.yml/badge.svg)](https://github.com/dkupratis-debug/access-review-diff/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

**Three grants were approved. Three are active. Who gained owner access?**

This offline Python tool compares the principal, scope and role on every row. The fictional exports have the same number of grants, yet one account gained owner access and two approved grants are missing.

[Sample report](examples/report.json) · [Tests](tests/) · [Security](SECURITY.md) · [Follow Dave on GitHub](https://github.com/dkupratis-debug)

## Demo

![Dark terminal recording of the access review CLI comparing the fictional approved and current CSV exports, printing the JSON drift report, then comparing the approved file with itself](assets/demo.gif)

This recording runs `python3 -m access_review_diff` on the included fictional sample exports. The first command prints the JSON report and exits 1: builder-01 gained owner on staging/payments, triager-01 gained viewer on staging/support, and two approved grants are missing. The second command compares `examples/approved.csv` with itself, prints empty grant lists, and exits 0.

## Try the review

Use Python 3.12 or newer from the repository root. The tool uses only the standard library.

```sh
python -m access_review_diff examples/approved.csv examples/current.csv
python -m access_review_diff examples/approved.csv examples/approved.csv
```

The first command deliberately exits **1**. The second compares identical inputs and exits **0**. An invalid or incomplete comparison returns **2**.

| Scope | Principal | [Approved](examples/approved.csv) | [Current](examples/current.csv) |
| --- | --- | --- | --- |
| staging/payments | builder-01 | maintainer | **owner** |
| staging/payments | operator-01 | reader | — |
| staging/support | triager-01 | — | viewer |
| staging/reports | analyst-01 | reader | reader |

Review the owner grant first. Confirm the change with the resource owner before taking action. A role change appears twice in the report because one grant was added and another disappeared. The tool never modifies accounts or permissions.

## Input and review rules

Use UTF-8 CSV files with a header containing `principal`, `scope` and `role`. Each input is limited to 512 KiB and 4,000 rows. Duplicate grants and malformed rows fail the review. Identifiers must be 1 to 120 ASCII characters, starting with a letter or digit and continuing with letters, digits or `@._:/-`.

Identifiers are validated exactly as supplied: surrounding spaces, tabs, line breaks and non-ASCII whitespace are rejected rather than trimmed. This also applies to `--privileged-role` values. Grant comparisons preserve case. Priority matching ignores case and defaults to `admin` and `owner`. Repeat `--privileged-role` to replace the default list.

The JSON report includes principal, scope and role identifiers. Use fictional data when sharing results and keep real reports private.

## Tests

```sh
python -m unittest discover -s tests -v
```

CI exercises the CLI and the example report on Ubuntu and Windows with read-only repository permissions. Tests cover reordered inputs, scope changes, custom priority roles, duplicate rows and invalid inputs, including whitespace at identifier boundaries in either export.

[MIT license](LICENSE) · [Project notes](https://dkupratis-debug.github.io/dave/)
