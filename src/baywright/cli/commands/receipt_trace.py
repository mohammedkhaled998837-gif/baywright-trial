"""
One receipt's lines against the stock it moved, under the receipt group.
"""

from __future__ import annotations

import click

from baywright.cli.commands.receipts import receipt_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import receipt_trace

LINE_HEADERS = ("LINE", "SKU", "LOT", "CLAIMED")
MOVE_HEADERS = ("AT", "KIND", "SKU", "PLACE", "MOVED")


@receipt_group.command("trace")
@click.argument("number")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the movements as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def receipt_trace_command(app: AppContext, number: str, csv_target: str | None) -> int:
    """What a receipt claims against what its posting actually moved."""
    found = app.read(receipt_trace.trace, number=number)
    if csv_target is not None:
        return emit_csv(
            headers=MOVE_HEADERS,
            rows=[
                [move.at, move.kind, move.sku, move.place or "", move.quantity.format()]
                for move in found.moves
            ],
            target=csv_target,
            label="moves",
        )
    if app.json_output:
        emit_json(
            {
                "number": found.number,
                "supplier": found.supplier,
                "status": found.status,
                "posted": found.posted,
                "claimed": found.claimed.format(),
                "moved": found.moved.format(),
                "balanced": found.balanced,
                "places": found.places,
                "putaways": [
                    {
                        "at": move.at,
                        "kind": move.kind,
                        "sku": move.sku,
                        "place": move.place,
                        "quantity": move.quantity.format(),
                    }
                    for move in found.putaways
                ],
                "lines": [
                    {
                        "line_no": line.line_no,
                        "sku": line.sku,
                        "lot": line.lot_code,
                        "quantity": line.quantity.format(),
                    }
                    for line in found.lines
                ],
                "moves": [
                    {
                        "at": move.at,
                        "kind": move.kind,
                        "sku": move.sku,
                        "place": move.place,
                        "quantity": move.quantity.format(),
                    }
                    for move in found.moves
                ],
            }
        )
        return 0
    emit_line(f"{found.number} from {found.supplier}, {found.status}")
    if found.lines:
        rows = [
            [str(line.line_no), line.sku, line.lot_code or "-", line.quantity.format()]
            for line in found.lines
        ]
        emit_line(render_table(LINE_HEADERS, rows))
    else:
        emit_line("this receipt has no lines")
    if found.moves:
        rows = [
            [move.at, move.kind, move.sku, move.place or "-", move.quantity.format()]
            for move in found.moves
        ]
        emit_line(render_table(MOVE_HEADERS, rows))
    else:
        emit_line("this receipt has not moved any stock")
    if found.putaways:
        rows = [
            [move.at, move.kind, move.sku, move.place or "-", move.quantity.format()]
            for move in found.putaways
        ]
        emit_line(render_table(MOVE_HEADERS, rows))
    if found.places:
        emit_line(f"put away to {', '.join(found.places)}")
    verdict = "matches" if found.balanced else "does not match"
    emit_line(f"claims {found.claimed.format()}, moved {found.moved.format()}, {verdict}")
    return 0
