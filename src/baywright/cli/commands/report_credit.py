"""The report that puts open money beside the credit limit each customer was given.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command still appears under ``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import exposure

EXPOSURE_HEADERS = ("CUSTOMER", "NAME", "LIMIT", "OPEN", "HEADROOM", "OVER")


def exposure_row(entry: exposure.CustomerExposure) -> list[str]:
    """One customer as a table row."""
    return [
        entry.customer,
        entry.name,
        "none" if entry.limit is None else entry.limit.format(),
        entry.open.format(),
        "none" if entry.headroom is None else entry.headroom.format(),
        "yes" if entry.over else "no",
    ]


def exposure_dict(entry: exposure.CustomerExposure) -> dict[str, object]:
    """One customer as a JSON-ready mapping."""
    return {
        "customer": entry.customer,
        "name": entry.name,
        "limit": None if entry.limit is None else entry.limit.format(),
        "open": entry.open.format(),
        "headroom": None if entry.headroom is None else entry.headroom.format(),
        "over": entry.over,
    }


@report_group.command("exposure")
@click.option("--over", "over_only", is_flag=True, help="Only the customers past their limit.")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def exposure_command(app: AppContext, over_only: bool, csv_target: str | None) -> int:
    """How much of the book each customer holds, against the limit they were given."""
    found = app.read(exposure.report, over_only=over_only)
    if csv_target is not None:
        return emit_csv(
            headers=EXPOSURE_HEADERS,
            rows=[exposure_row(entry) for entry in found.customers],
            target=csv_target,
            label="customers",
        )
    if app.json_output:
        emit_json(
            {
                "limited": found.limited,
                "over_limit": found.over_limit,
                "open_with_limits": found.open_with_limits.format(),
                "open_without_limits": found.open_without_limits.format(),
                "customers": [exposure_dict(entry) for entry in found.customers],
            }
        )
        return 0
    emit_line(
        f"{found.over_limit} of {found.limited} customers with a limit are over it; "
        f"{found.open_without_limits.format()} of open money has no limit behind it"
    )
    if not found.customers:
        emit_line("no customer holds open money")
        return 0
    emit_line(render_table(EXPOSURE_HEADERS, [exposure_row(entry) for entry in found.customers]))
    return 0
