"""Where output goes.

The answer goes to stdout; diagnostics go to stderr. A command that supports
``--json`` writes exactly one JSON document to stdout so a caller can pipe it
into a parser without filtering log noise out first.
"""

from __future__ import annotations

import json
import sys
from typing import IO, Any


def emit_line(text: str, *, stream: IO[str] | None = None) -> None:
    target = sys.stdout if stream is None else stream
    print(text, file=target)


def emit_json(payload: Any, *, stream: IO[str] | None = None) -> None:
    target = sys.stdout if stream is None else stream
    print(json.dumps(payload, indent=2, sort_keys=False, default=str), file=target)
