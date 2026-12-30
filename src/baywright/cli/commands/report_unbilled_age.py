"""The unbilled-age page: how long the priced work has waited for a bill.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.
"""

from __future__ import annotations

from datetime import date

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.store import unbilled_age

CHARGE_HEADERS = ("CHARGE", "KIND", "PERIOD END", "DAYS", "AMOUNT")
BAND_HEADERS = ("BAND", "CHARGES", "AMOUNT")


@report_group.command("unbilled-age")
@click.option(
    "--by-band",
    "by_band",
    is_flag=True,
    help="One line per band of waiting instead of one line per charge.",
)
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Age the charges as of this day, YYYY-MM-DD; today when left out.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def unbilled_age_command(
    app: AppContext, by_band: bool, as_of: str | None, csv_target: str | None
) -> int:
    """How long each charge with no bill has been waiting since its period ended."""
    today = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    if by_band:
        return _by_band(app, today, csv_target)
    found = app.read(unbilled_age.aged, as_of=today)
    rows = [
        [
            entry.charge_id,
            entry.kind,
            entry.period_end.isoformat(),
            str(entry.days),
            entry.amount.format(),
        ]
        for entry in found
    ]
    if csv_target is not None:
        return emit_csv(headers=CHARGE_HEADERS, rows=rows, target=csv_target, label="charges")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "as_of": today.isoformat(),
                "charges": [
                    {
                        "charge": entry.charge_id,
                        "kind": entry.kind,
                        "period_end": entry.period_end.isoformat(),
                        "days": entry.days,
                        "amount": entry.amount.format(),
                    }
                    for entry in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("every priced charge is on a bill")
        return 0
    emit_line(render_table(CHARGE_HEADERS, rows))
    oldest = found[0]
    emit_line(
        f"{len(found)} charges waiting, the oldest {oldest.days} days from "
        f"{oldest.period_end.isoformat()}"
    )
    return 0


def _by_band(app: AppContext, today: date, csv_target: str | None) -> int:
    """The same charges gathered into the fixed bands of waiting."""
    found = app.read(unbilled_age.bands, as_of=today)
    rows = [[band.label, str(band.charges), band.amount.format()] for band in found]
    if csv_target is not None:
        return emit_csv(headers=BAND_HEADERS, rows=rows, target=csv_target, label="bands")
    if app.json_output:
        emit_json(
            {
                "count": len(found),
                "as_of": today.isoformat(),
                "bands": [
                    {
                        "band": band.label,
                        "charges": band.charges,
                        "amount": band.amount.format(),
                    }
                    for band in found
                ],
            }
        )
        return 0
    if not found:
        emit_line("every priced charge is on a bill")
        return 0
    emit_line(render_table(BAND_HEADERS, rows))
    waiting = sum(band.amount.cents for band in found)
    emit_line(f"{len(found)} bands, {_money(waiting)} waiting for a bill")
    return 0


def _money(cents: int) -> str:
    """Render a raw cents total the way every money column on this page is written."""
    whole, remainder = divmod(abs(cents), 100)
    sign = "-" if cents < 0 else ""
    return f"{sign}{whole}.{remainder:02d}"
