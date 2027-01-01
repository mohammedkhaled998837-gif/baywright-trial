"""Reading a statement of receipts into the books, one judged line at a time.

The command prints what the file would do and writes nothing unless `--record` is given,
because a statement is somebody else's record of the truth and the first thing to do with
it is compare. Every line is printed with its number, so a bad row can be found in the file
the person actually has open.
"""

from __future__ import annotations

from pathlib import Path

import click

from baywright.cli.commands.invoice import invoice_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_json, emit_line
from baywright.store import reconcile

IMPORT_HEADERS = ("LINE", "INVOICE", "PAID ON", "AMOUNT", "REFERENCE", "PROBLEM")


def _row_cells(row: reconcile.ImportRow) -> list[str]:
    return [
        str(row.line),
        row.invoice,
        "" if row.paid_on is None else row.paid_on.isoformat(),
        "" if row.amount is None else row.amount.format(),
        row.reference or "",
        row.duplicate_detail or row.problem or "",
    ]


def _row_dict(row: reconcile.ImportRow) -> dict[str, object]:
    return {
        "line": row.line,
        "invoice": row.invoice,
        "paid_on": None if row.paid_on is None else row.paid_on.isoformat(),
        "amount": None if row.amount is None else row.amount.format(),
        "reference": row.reference,
        "problem": row.problem,
        "duplicate": row.duplicate_detail,
    }


@invoice_group.command("import")
@click.option(
    "--file",
    "file_path",
    required=True,
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    help="Statement of receipts as CSV: paid_on,amount,invoice,reference.",
)
@click.option(
    "--customer",
    "customer",
    default=None,
    help="Partner code to settle against when a line leaves the invoice out.",
)
@click.option(
    "--record",
    "record",
    is_flag=True,
    help="Write the payments for the clean lines instead of only showing them.",
)
@click.option("--separate", is_flag=True, help="Confirm repeated references are separate payments.")
@click.pass_obj
def import_command(
    app: AppContext, file_path: Path, customer: str | None, record: bool, separate: bool
) -> int:
    """Match a statement of receipts to the bills it pays, and record it."""
    text = file_path.read_text(encoding="utf-8")
    database = app.require_database()
    plan = reconcile.plan(
        database.read(), text=text, customer=customer, separate=separate, today=app.today()
    )
    written = 0
    if record and plan.payable:
        written = app.write(reconcile.apply, plan_in=plan)
    if app.json_output:
        emit_json(
            {
                "rows": [_row_dict(row) for row in plan.rows],
                "payable": plan.payable,
                "problems": plan.problems,
                "total": plan.total.format(),
                "recorded": written,
            }
        )
        return 0 if plan.problems == 0 else 1
    emit_line(
        f"{plan.payable} of {len(plan.rows)} lines can be paid, worth {plan.total.format()}; "
        f"{plan.problems} need a look"
    )
    for row in plan.rows:
        emit_line("  " + "  ".join(cell for cell in _row_cells(row) if cell))
    if record:
        emit_line(f"recorded {written} payments")
    elif plan.payable:
        emit_line("nothing was written; run again with --record to pay these")
    return 0 if plan.problems == 0 else 1
