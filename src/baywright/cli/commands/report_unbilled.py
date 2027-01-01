"""The unbilled page: the charges that never made it onto a bill."""

from __future__ import annotations

import click

from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.options import CSV_OPTION
from baywright.cli.render.report import emit_report, format_cents
from baywright.store import tariff, unbilled

CHARGE_HEADERS = ("CHARGE", "KIND", "PERIOD START", "PERIOD END", "AMOUNT")
PERIOD_HEADERS = ("PERIOD START", "PERIOD END", "KIND", "CHARGES", "AMOUNT")


@report_group.command("unbilled")
@click.option(
    "--by-period",
    "by_period",
    is_flag=True,
    help="One line per period priced instead of one line per charge.",
)
@CSV_OPTION
@click.pass_obj
def unbilled_command(app: AppContext, by_period: bool, csv_target: str | None) -> int:
    """The priced work no live bill has asked a customer to pay for."""
    gaps = app.read(tariff.gaps)
    if by_period:
        return _by_period(app, csv_target, gaps)
    found = app.read(unbilled.charges)
    rows = [
        [
            entry.charge_id,
            entry.kind,
            entry.period_start.isoformat(),
            entry.period_end.isoformat(),
            entry.amount.format(),
        ]
        for entry in found
    ]

    problems = [entry.problem for entry in found]
    headers = _explain(CHARGE_HEADERS, rows, problems, gaps)

    def closing() -> str:
        if not found:
            return "no priced charges waiting"
        waiting = sum(entry.amount.cents for entry in found)
        oldest = found[0].period_start.isoformat()
        return f"{len(found)} charges worth {format_cents(waiting)} have no bill, from {oldest}"

    return emit_report(
        app,
        headers=headers,
        rows=rows,
        target=csv_target,
        label="charges",
        document=lambda: (
            {
                "count": len(found),
                "missing_rates": gaps,
                "total": app.read(unbilled.total).format(),
                "charges": [
                    {
                        "charge": entry.charge_id,
                        "kind": entry.kind,
                        "period_start": entry.period_start.isoformat(),
                        "period_end": entry.period_end.isoformat(),
                        "amount": entry.amount.format(),
                        "currency": entry.currency,
                        "problem": entry.problem,
                    }
                    for entry in found
                ],
            }
        ),
        empty="every priced charge is on a bill",
        closing=closing,
    )


def _explain(
    headers: tuple[str, ...], rows: list[list[str]], problems: list[str], gaps: list[dict[str, str]]
) -> tuple[str, ...]:
    if not gaps and not any(problems):
        return headers
    for row, problem in zip(rows, problems, strict=True):
        row.append(problem)
    for gap in gaps:
        if headers == CHARGE_HEADERS:
            row = ["", gap["source"], gap["period_start"], gap["period_end"], ""]
        else:
            row = [gap["period_start"], gap["period_end"], gap["source"], "", ""]
        rows.append([*row, tariff.warning(gap)])
    return (*headers, "REASON")


def _by_period(app: AppContext, csv_target: str | None, gaps: list[dict[str, str]]) -> int:
    """The same charges gathered by the period that priced them."""
    found = app.read(unbilled.by_period)
    hints: dict[tuple[str, str, str], set[str]] = {}
    for entry in app.read(unbilled.charges):
        if entry.problem:
            hints.setdefault(
                (entry.kind, str(entry.period_start), str(entry.period_end)), set()
            ).add(entry.problem)
    problems = [
        ", ".join(
            sorted(hints.get((group.kind, str(group.period_start), str(group.period_end)), set()))
        )
        for group in found
    ]
    rows = [
        [
            entry.period_start.isoformat(),
            entry.period_end.isoformat(),
            entry.kind,
            str(entry.charges),
            entry.amount.format(),
        ]
        for entry in found
    ]

    def closing() -> str:
        waiting = sum(entry.amount.cents for entry in found)
        return f"{len(found)} periods have charges with no bill, worth {format_cents(waiting)}"

    return emit_report(
        app,
        headers=_explain(PERIOD_HEADERS, rows, problems, gaps),
        rows=rows,
        target=csv_target,
        label="periods",
        document=lambda: (
            {
                "count": len(found),
                "missing_rates": gaps,
                "periods": [
                    {
                        "period_start": entry.period_start.isoformat(),
                        "period_end": entry.period_end.isoformat(),
                        "kind": entry.kind,
                        "charges": entry.charges,
                        "problem": problem,
                        "amount": entry.amount.format(),
                    }
                    for entry, problem in zip(found, problems, strict=True)
                ],
            }
        ),
        empty="every priced charge is on a bill",
        closing=closing,
    )
