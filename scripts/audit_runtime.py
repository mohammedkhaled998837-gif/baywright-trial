"""Audit the dependencies the product ships, not the ones the toolchain needs.

`pip-audit` in a development environment sees the test and tooling packages too,
and those are not what a user installs. That matters here for a concrete reason:
`pip-audit` itself pulls `filelock`, whose fixed releases require Python 3.11,
while this package supports 3.10 - so auditing the whole environment reports a
vulnerability in the audit tool's own dependency chain that no user can install
and no version can fix on 3.10. Auditing the exported runtime set answers the
question a release actually asks: what does someone who installs this package get?

The export is written to a temporary file because that is the interface pip-audit
takes, and the file is removed when the audit finishes.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UV = os.environ.get("UV", "uv")


def main() -> int:
    with tempfile.TemporaryDirectory() as directory:
        requirements = Path(directory) / "runtime.txt"
        exported = subprocess.run(
            [
                UV,
                "export",
                "--locked",
                "--no-dev",
                "--no-emit-project",
                "--format",
                "requirements-txt",
                "-o",
                str(requirements),
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        if exported.returncode != 0:
            print(f"uv export failed: {exported.stderr.strip()}", file=sys.stderr)
            return 1
        # uv already pinned the transitive dependencies. Resolving them again
        # would bootstrap pip with ensurepip in a second virtual environment.
        audited = subprocess.run(
            [
                sys.executable,
                "-m",
                "pip_audit",
                "--strict",
                "--no-deps",
                "--disable-pip",
                "-r",
                str(requirements),
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        print(audited.stdout.strip() or audited.stderr.strip())
        return audited.returncode


if __name__ == "__main__":
    raise SystemExit(main())
