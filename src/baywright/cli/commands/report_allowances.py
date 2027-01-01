"""The allowances page: what was written off and credited, by the reason somebody wrote."""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.money import sum_money
from baywright.store import allowances


def _row(entry: allowances.Allowance) -> list[str]:
    """One reason as a row of the page."""
    return [
        entry.reason,
        str(entry.written_off),
        str(entry.credited),
        entry.written_off_money.format(),
        entry.credited_money.format(),
    ]


@report_group.command("allowances")
@click.option(
    "--since",
    "since",
    default=None,
    help="Only what was given up or back since this day, YYYY-MM-DD.",
)
@CSV_OPTION
@click.pass_obj
def allowances_command(app: AppContext, since: str | None, csv_target: str | None) -> int:
    """What was written off and credited, grouped by the reason given."""
    start = None if since is None else day_from_text(since, field="since")
    found = app.read(allowances.report, since=start)

    def closing() -> str:
        total = sum_money([entry.total for entry in found])
        return f"{len(found)} reasons, {total.format()} given up or back"

    return emit_report(
        app,
        headers=("REASON", "WRITTEN OFF", "CREDITED", "WRITTEN OFF MONEY", "CREDITED MONEY"),
        rows=[_row(entry) for entry in found],
        target=csv_target,
        label="reasons",
        document=lambda: {
            "count": len(found),
            "total": sum_money([entry.total for entry in found]).format(),
            "reasons": [
                {
                    "reason": entry.reason,
                    "written_off": entry.written_off,
                    "credited": entry.credited,
                    "written_off_money": entry.written_off_money.format(),
                    "credited_money": entry.credited_money.format(),
                }
                for entry in found
            ],
        },
        empty="nothing has been written off or credited",
        closing=closing,
    )
