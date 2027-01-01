"""The cover page: how many days of stock each item has left, at the rate it leaves."""

from __future__ import annotations

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report
from baywright.store import cover

COVER_HEADERS = ("SKU", "NAME", "ON HAND", "SHIPPED", "DAYS LEFT")


def _row(entry: cover.CoverRow) -> list[str]:
    """One item as a row of the page, with the cover said in words when there is none."""
    if entry.out:
        left = "out"
    elif entry.days_of_cover is None:
        left = "no shipments"
    else:
        left = f"{entry.days_of_cover:.1f}"
    return [
        entry.sku,
        entry.name,
        entry.on_hand.format(),
        entry.shipped.format(),
        left,
    ]


@report_group.command("cover")
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Day to measure the cover on, YYYY-MM-DD. Default: today.",
)
@click.option(
    "--days",
    "window_days",
    type=int,
    default=cover.DEFAULT_WINDOW_DAYS,
    show_default=True,
    help="How many days back the shipment rate is measured over.",
)
@click.option(
    "--thin",
    "thin",
    is_flag=True,
    help="Only the items that run out inside the window they were measured over.",
)
@CSV_OPTION
@click.pass_obj
def cover_command(
    app: AppContext,
    as_of: str | None,
    window_days: int,
    thin: bool,
    csv_target: str | None,
) -> int:
    """How many days of each item are left, the ones about to run out first."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(cover.report, as_of=day, window_days=window_days)
    if thin:
        found = [entry for entry in found if entry.out or entry.thin]

    def closing() -> str:
        missing = sum(1 for entry in found if entry.out)
        short = sum(1 for entry in found if entry.thin)
        return f"{len(found)} items, {missing} out, {short} with less than {window_days} days left"

    return emit_report(
        app,
        headers=COVER_HEADERS,
        rows=[_row(entry) for entry in found],
        target=csv_target,
        label="items",
        document=lambda: (
            {
                "as_of": day.isoformat(),
                "window_days": window_days,
                "count": len(found),
                "out": sum(1 for entry in found if entry.out),
                "thin": sum(1 for entry in found if entry.thin),
                "items": [
                    {
                        "sku": entry.sku,
                        "name": entry.name,
                        "on_hand": entry.on_hand.format(),
                        "shipped": entry.shipped.format(),
                        "days_of_cover": (
                            None if entry.days_of_cover is None else round(entry.days_of_cover, 1)
                        ),
                        "out": entry.out,
                    }
                    for entry in found
                ],
            }
        ),
        empty=f"no active item as of {day.isoformat()}",
        closing=closing,
    )
