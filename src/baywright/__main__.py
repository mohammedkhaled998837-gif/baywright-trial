"""Allow ``python -m baywright``.

The status has to leave the process, not be returned from :func:`main` and
dropped: a script or a container that runs the module sees exit 0 for a failed
command if the status is only a return value. ``run`` returns it, so it is raised
here and the console script and the module report the same code.
"""

from __future__ import annotations

import sys

from baywright.cli.main import run

if __name__ == "__main__":  # pragma: no cover - exercised through the module entry point
    sys.exit(run())
