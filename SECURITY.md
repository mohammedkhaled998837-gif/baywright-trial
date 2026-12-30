# Security

## Reporting a vulnerability

Report suspected vulnerabilities privately to the maintainer rather than in a
public issue. Include the version, the command that reproduces the problem, and
the smallest database or CSV that shows it.

## What Baywright protects, and what it does not

Baywright is a single-operator tool that runs on the machine holding the
warehouse database. Its security posture is stated plainly here so nobody builds
on an assumption it does not support.

**On-disk protection.** The data directory and its backup directory are created
with mode `0700`. The database file is created with mode `0600`. Backups inherit
the same mode. Nothing else is written outside those directories except logs on
stderr and whatever path a command is explicitly told to write.

**Actor attribution, not authentication.** Every mutation records an actor, and
the actor is required and non-blank. The name is taken from `--actor`, then
`BAY_ACTOR`, then the operating-system account. It records who to ask about a
change; it does **not** prove who made it, and it cannot stop anyone with write
access to the database file. A deployment that needs authenticated operators runs
Baywright under one account per operator, or wraps it in a service that sets
`--actor` from an authenticated identity.

**Segregation of duties.** The commands that create a receipt and the commands
that post it are separate, and the audit trail records both, so an operator who
both receives and approves stock leaves a trace of doing so. Baywright does not
enforce a two-person rule; it makes the pattern visible.

**SQL.** Every value is a bound parameter. IN-lists are bound as a single JSON
parameter expanded by `json_each`, and identifiers only ever come from a closed
allowlist, never from user text.

**Secrets.** Baywright reads configuration from the environment and from a TOML
file. It has no credential of its own. The optional crash-reporting endpoint is
configured with `BAY_SENTRY_DSN`; when unset, no telemetry code path runs and no
data leaves the machine. `.env` files are ignored by git and a test fails if one
is ever tracked.

**Money.** Amounts are integer cents and quantities are integer milli-units.
A value that would need a fraction of either is refused with a typed error
rather than rounded, so a report cannot drift from the ledger.

## Supported versions

Fixes land on the latest minor release. Older releases receive no backports.

## Known exceptions

One dependency of the *development* toolchain has an advisory with no fixed
release that supports this package's Python floor, and it is recorded here rather
than ignored:

| Package | Advisory | Why it is not fixed | Does a user install it? |
| --- | --- | --- | --- |
| `filelock` 4.1.0 | CVE-2026-144388 (and the 4.2.1 series) | Every release that fixes it requires Python 3.11, and this package supports 3.10 | No: it arrives through `pip-audit`'s cache plugin, which is a development extra |

The dependency audit is `pip-audit`, run through `scripts/audit_runtime.py` on
the exported runtime set
(`scripts/audit_runtime.py`), which is what someone who installs the package
gets. Auditing the whole development environment would report this advisory on
every build for a package no user installs. If a fixed `filelock` ever supports
3.10, the pin moves and this table loses its row.
