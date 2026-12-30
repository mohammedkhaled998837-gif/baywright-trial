"""
Writing a file the operator asked for, without destroying one they already had.

A report written to ``report.csv`` used to replace whatever was already at that path,
silently. That is the one mistake in this program that cannot be undone by reading the
ledger: the old file is gone, and the person who had it finds out later.

So every file this program writes goes through :func:`write_text`, which refuses a path that
already exists unless the run said ``--force``. The refusal names the file, so the operator
can pick another name, and the message says what ``--force`` would do.
"""

from __future__ import annotations

from contextvars import ContextVar
from pathlib import Path

from baywright.errors import ConflictError

_PERMITTED: ContextVar[bool] = ContextVar("overwrite_permitted", default=False)


def permit_overwrite(permitted: bool) -> None:
    """Record the operator's ``--force`` for this run, so every write path sees it.

    The flag belongs to the run and not to each command: a report, an export, a letter and a saved
    list all write files, and asking each of them to carry the flag is how one ends up without it.
    """
    _PERMITTED.set(permitted)


def write_text(path: Path, text: str, *, force: bool | None = None) -> Path:
    """Write ``text`` to ``path``, refusing to replace a file that is already there.

    ``force`` is the operator's explicit permission to overwrite, and nothing else is: a missing
    flag is a refusal, not a default.
    """
    permitted = _PERMITTED.get() if force is None else force
    if path.exists() and not permitted:
        raise ConflictError(
            "a file is already there: pass --force to replace it",
            path=str(path),
            hint="choose another name, or pass --force to overwrite it",
        )
    path.write_text(text, encoding="utf-8")
    return path
