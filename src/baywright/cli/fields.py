"""Read, set or clear one field without changing how the store validates it."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Protocol

import click

from baywright.cli.context import AppContext
from baywright.cli.render import emit_json, emit_line
from baywright.store import items
from baywright.store.order_copy import CopiedOrder
from baywright.store.receipt_copy import CopiedReceipt


def change_requested(option: str, value: str | int | None, clear: bool) -> bool:
    """Reject conflicting options before looking up the record."""
    if value is not None and clear:
        raise click.UsageError(f"give --{option} or --clear, not both")
    return clear or value is not None


def emit_field(
    app: AppContext,
    key: str,
    identifier: str,
    field: str,
    value: str | int | None,
    *,
    changed: bool,
    missing: str,
    present: str,
) -> int:
    if app.json_output:
        emit_json({key: identifier, field: value})
    elif value is None or value == "":
        suffix = " now" if changed else ""
        emit_line(f"{identifier} has no {missing}{suffix}")
    else:
        emit_line(f"{identifier}{present}")
    return 0


def emit_note(app: AppContext, number: str, note: str, *, changed: bool) -> int:
    return emit_field(
        app, "number", number, "note", note, changed=changed, missing="note", present=f": {note}"
    )


def date_text(value: datetime | None) -> str:
    return "" if value is None else value.date().isoformat()


def emit_copy(app: AppContext, copied: CopiedOrder | CopiedReceipt) -> int:
    if app.json_output:
        emit_json({"number": copied.number, "source": copied.source, "lines": copied.lines})
    else:
        emit_line(f"copied {copied.lines} lines from {copied.source} into {copied.number}")
    return 0


class ItemChange(Protocol):
    @property
    def sku(self) -> str: ...

    @property
    def after(self) -> int | None: ...


def item_measure(
    app: AppContext,
    sku: str,
    option: str,
    value: int | None,
    clear: bool,
    *,
    field: str,
    read: Callable[[items.Item], int | None],
    write: Callable[[str], ItemChange],
    missing: str,
    describe: Callable[[int], str],
) -> int:
    changing = change_requested(option, value, clear)
    item = app.read(lambda tx: items.require_by_sku(tx, sku))
    if changing:
        changed = write(item.id)
        code, amount = changed.sku, changed.after
    else:
        code, amount = item.sku, read(item)
    return emit_field(
        app,
        "sku",
        code,
        field,
        amount,
        changed=changing,
        missing=missing,
        present="" if amount is None else describe(amount),
    )
