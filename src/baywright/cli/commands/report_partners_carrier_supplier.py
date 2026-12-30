"""The carrier-suppliers page: one company bringing and carrying.

Its own module because the partner reports in :mod:`baywright.cli.commands.report_partner`
already fill a page; the group object is imported from there so the command sits under
``bay report`` with the others.
"""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import partners_carrier_supplier

EMPTY_HEADERS = ("CODE", "NAME")


@report_group.command("partners-carrier-supplier")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def partners_carrier_supplier_command(app: AppContext, csv_target: str | None) -> int:
    """Partners that both bring stock and carry it, which are two accounts for one company."""
    found = app.read(partners_carrier_supplier.carrier_suppliers)
    rows = [[row.code, row.name] for row in found]
    if csv_target is not None:
        return emit_csv(headers=EMPTY_HEADERS, rows=rows, target=csv_target, label="partners")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "partners": [{"code": row.code, "name": row.name} for row in found],
            }
        )
        return 0
    if not found:
        emit_line("no partner both brings and carries stock")
        return 0
    emit_line(render_table(EMPTY_HEADERS, rows))
    emit_line(f"{len(found)} partners both bring and carry stock")
    return 0
