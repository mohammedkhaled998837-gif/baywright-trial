"""The invoice-number page: which numbers in the run nobody holds a bill for."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import invoice_audit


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
@CSV_OPTION
@click.pass_obj
def invoice_gaps_command(app: AppContext, csv_target: str | None) -> int:
    """The invoice numbers nobody holds a bill for, run by run."""
    found = app.read(invoice_audit.runs)

    def closing() -> str:
        gaps = sum(len(run.missing) for run in found)
        if gaps == 0:
            return "every number in every run is accounted for"
        return f"{gaps} numbers in the runs have no bill"

    return emit_report(
        app,
        headers=("PREFIX", "FIRST", "LAST", "ISSUED", "MISSING"),
        rows=[_row(run) for run in found],
        target=csv_target,
        label="runs",
        document=lambda: {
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
        },
        empty="no invoice has been issued yet",
        closing=closing,
    )
