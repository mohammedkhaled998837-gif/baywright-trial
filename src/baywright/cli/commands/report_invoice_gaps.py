"""The invoice-number page: which numbers in the run nobody holds a bill for.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import invoice_audit

GAP_HEADERS = ("PREFIX", "FIRST", "LAST", "ISSUED", "MISSING")


def _row(run: invoice_audit.NumberRun) -> list[str]:
    """One numbering run as a row of the page."""
    return [
        run.prefix,
        str(run.first),
        str(run.last),
        str(run.issued),
        ", ".join(str(value) for value in run.missing),
    ]


@report_group.command("invoice-gaps")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def invoice_gaps_command(app: AppContext, csv_target: str | None) -> int:
    """The invoice numbers nobody holds a bill for, run by run."""
    found = app.read(invoice_audit.runs)
    rows = [_row(run) for run in found]
    if csv_target is not None:
        return emit_csv(headers=GAP_HEADERS, rows=rows, target=csv_target, label="runs")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "gaps": sum(len(run.missing) for run in found),
                "runs": [
                    {
                        "prefix": run.prefix,
                        "first": run.first,
                        "last": run.last,
                        "issued": run.issued,
                        "missing": run.missing,
                    }
                    for run in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("no invoice has been issued yet")
        return 0
    emit_line(render_table(GAP_HEADERS, rows))
    gaps = sum(len(run.missing) for run in found)
    if gaps == 0:
        emit_line("every number in every run is accounted for")
        return 0
    emit_line(f"{gaps} numbers in the runs have no bill")
    return 0
