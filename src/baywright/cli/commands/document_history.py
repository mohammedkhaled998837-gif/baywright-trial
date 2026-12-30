"""
Reading what has been changed on a receipt or an order.

The two commands differ only in which document they resolve, so they live together instead
of filling the receipt and order pages.
"""

from __future__ import annotations

import json

import click

from baywright.cli.commands.invoice import invoice_group
from baywright.cli.commands.lots import lot_group
from baywright.cli.commands.master_data import item_group, location_group
from baywright.cli.commands.orders import order_group
from baywright.cli.commands.receipts import receipt_group
from baywright.cli.context import AppContext
from baywright.cli.options import LIMIT_OPTION
from baywright.cli.render import emit_json, emit_line, render_table
from baywright.store import document_history

HEADERS = ("WHEN", "ACTION", "ACTOR", "DETAIL")


def _rows(entries: tuple[dict[str, object], ...]) -> list[list[str]]:
    """Turn audit rows into table rows, oldest change last."""
    return [
        [
            str(entry["occurred_at"]),
            str(entry["action"]),
            str(entry["actor"]),
            json.dumps(entry["detail"], sort_keys=True),
        ]
        for entry in entries
    ]


def _print(history: document_history.DocumentHistory) -> None:
    """Print one document's history under a one-line summary."""
    emit_line(render_table(HEADERS, _rows(history.entries)))
    actors = ", ".join(history.actors)
    emit_line(
        f"{history.count} changes on {history.number}, last {history.last_action} by {actors}"
    )


@receipt_group.command("history")
@click.argument("number")
@LIMIT_OPTION
@click.pass_obj
def receipt_history_command(app: AppContext, number: str, limit: int) -> int:
    """Show what was changed on one receipt, newest first, with who did it."""
    history = app.read(lambda tx: document_history.receipt_history(tx, number=number, limit=limit))
    if app.json_output:
        emit_json({"receipt": history.number, "history": list(history.entries)})
        return 0
    _print(history)
    return 0


@order_group.command("history")
@click.argument("number")
@LIMIT_OPTION
@click.pass_obj
def order_history_command(app: AppContext, number: str, limit: int) -> int:
    """Show what was changed on one order, newest first, with who did it."""
    history = app.read(lambda tx: document_history.order_history(tx, number=number, limit=limit))
    if app.json_output:
        emit_json({"order": history.number, "history": list(history.entries)})
        return 0
    _print(history)
    return 0


@item_group.command("history")
@click.argument("sku")
@LIMIT_OPTION
@click.pass_obj
def item_history_command(app: AppContext, sku: str, limit: int) -> int:
    """Show what was changed on one item, newest first, with who did it."""
    history = app.read(lambda tx: document_history.item_history(tx, sku=sku, limit=limit))
    if app.json_output:
        emit_json({"item": history.number, "history": list(history.entries)})
        return 0
    _print(history)
    return 0


@lot_group.command("history")
@click.argument("code")
@LIMIT_OPTION
@click.pass_obj
def lot_history_command(app: AppContext, code: str, limit: int) -> int:
    """Show what was changed on one lot, newest first, with who did it."""
    history = app.read(lambda tx: document_history.lot_history(tx, code=code, limit=limit))
    if app.json_output:
        emit_json({"lot": history.number, "history": list(history.entries)})
        return 0
    _print(history)
    return 0


@invoice_group.command("history")
@click.argument("number")
@LIMIT_OPTION
@click.pass_obj
def invoice_history_command(app: AppContext, number: str, limit: int) -> int:
    """Show what was changed on one invoice, newest first, with who did it."""
    history = app.read(lambda tx: document_history.invoice_history(tx, number=number, limit=limit))
    if app.json_output:
        emit_json({"invoice": history.number, "history": list(history.entries)})
        return 0
    _print(history)
    return 0


@location_group.command("history")
@click.argument("code")
@LIMIT_OPTION
@click.pass_obj
def location_history_command(app: AppContext, code: str, limit: int) -> int:
    """Show what was changed on one location, newest first, with who did it."""
    history = app.read(lambda tx: document_history.location_history(tx, code=code, limit=limit))
    if app.json_output:
        emit_json({"location": history.number, "history": list(history.entries)})
        return 0
    _print(history)
    return 0
