"""The morning brief: the book, the letters and the fees in one pass.

Its own module because the money reports in
:mod:`baywright.cli.commands.report_finance` already fill a page; the group object is
imported from there so the command sits under ``bay report`` with the others.

Nothing is written unless ``--record`` is given, and what is written goes through the same
store calls the individual commands use, so the brief cannot do anything an operator could
not have done by hand.
"""

from __future__ import annotations

from pathlib import Path

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.invoice_letter import save_letter
from baywright.cli.commands.report import report_group
from baywright.cli.context import AppContext
from baywright.cli.render import emit_csv, emit_json, emit_line
from baywright.money import sum_money
from baywright.store import brief

BRIEF_HEADERS = ("MEASURE", "COUNT", "AMOUNT")


def _emit_holds(found: brief.Brief) -> None:
    """One line for the holds, which the brief carries when it read them."""
    if found.holds is None:
        return
    money = found.holds.money.format()
    emit_line(f"held      {len(found.holds.entries)} customers, {money} behind the stop")


def _brief_dict(found: brief.Brief) -> dict[str, object]:
    return {
        "as_of": found.as_of.isoformat(),
        "open_invoices": found.book.open_invoices,
        "open_money": found.book.open_money.format(),
        "overdue_invoices": found.book.overdue_invoices,
        "overdue_money": found.book.overdue_money.format(),
        "calls": len(found.calls),
        "letters": [letter.number for letter in found.letters],
        "letters_recorded": found.letters_recorded,
        "fees": found.fees.total.format(),
        "fees_recorded": found.fees_recorded,
        "write_off_candidates": len(found.candidates),
        "write_off_money": sum_money([entry.open for entry in found.candidates]).format(),
        "expected_weeks": found.book.expected_weeks,
        "expected_money": found.book.expected_money.format(),
        "held_customers": 0 if found.holds is None else len(found.holds.entries),
        "held_money": "0.00" if found.holds is None else found.holds.money.format(),
        "hold_suggestions": 0 if found.holds is None else len(found.holds.suggested),
    }


@report_group.command("brief")
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Day to run the morning for, YYYY-MM-DD. Default: today.",
)
@click.option(
    "--within-days",
    "within_days",
    type=int,
    default=14,
    show_default=True,
    help="How long a bill may go without a reminder before it needs one.",
)
@click.option(
    "--record",
    "record",
    is_flag=True,
    help="Log the reminders and charge the fees instead of only showing them.",
)
@click.option(
    "--weeks",
    "weeks",
    type=int,
    default=4,
    show_default=True,
    help="How many weeks ahead the expected money covers.",
)
@click.option(
    "--save-dir",
    "save_dir",
    default=None,
    type=click.Path(file_okay=False, path_type=Path),
    help="Write every drafted letter into this directory, one file per bill.",
)
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def brief_command(
    app: AppContext,
    as_of: str | None,
    within_days: int,
    record: bool,
    csv_target: str | None,
    save_dir: Path | None,
    weeks: int,
) -> int:
    """The book, the letters it needs and the late fees it has earned, in one pass."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    if record:
        found = app.write(brief.apply, as_of=day, within_days=within_days, weeks=weeks)
    else:
        found = app.read(brief.prepare, as_of=day, within_days=within_days, weeks=weeks)
    if save_dir is not None:
        save_dir.mkdir(parents=True, exist_ok=True)
        for letter in found.letters:
            save_letter(save_dir / f"{letter.number}.txt", letter)
        if not app.json_output and csv_target is None:
            emit_line(f"wrote {len(found.letters)} letters into {save_dir}")
            return 0
    if csv_target is not None:
        return emit_csv(
            headers=BRIEF_HEADERS,
            rows=[
                ["open bills", str(found.book.open_invoices), found.book.open_money.format()],
                ["late bills", str(found.book.overdue_invoices), found.book.overdue_money.format()],
                ["calls", str(len(found.calls)), ""],
                ["letters", str(len(found.letters)), ""],
                ["fees", str(len(found.fees.quotes)), found.fees.total.format()],
                [
                    "write-offs",
                    str(len(found.candidates)),
                    sum_money([entry.open for entry in found.candidates]).format(),
                ],
            ],
            target=csv_target,
            label="the morning",
        )
    if app.json_output:
        emit_json(_brief_dict(found))
        return 0
    emit_line(f"as of {found.as_of.isoformat()}")
    emit_line(f"open      {found.book.open_invoices} bills, {found.book.open_money.format()}")
    emit_line(f"late      {found.book.overdue_invoices} bills, {found.book.overdue_money.format()}")
    emit_line(f"calls     {len(found.calls)} to make today")
    _emit_holds(found)
    emit_line(
        f"expected  {found.book.expected_money.format()} due in the next "
        f"{found.book.expected_weeks} weeks"
    )
    if found.candidates:
        held = sum_money([entry.open for entry in found.candidates])
        emit_line(
            f"write-offs {len(found.candidates)} bills with nothing paid, {held.format()} to decide"
        )
    verb = "logged" if record else "ready"
    emit_line(f"letters   {len(found.letters)} {verb}, worth {found.fees.total.format()} in fees")
    for letter in found.letters:
        emit_line(f"  {letter.number} {letter.customer_name}: {letter.subject}")
    if found.fees.quotes:
        emit_line(
            f"fees      {len(found.fees.quotes)} quoted at each customer's own rate, "
            f"{found.fees.total.format()} in all"
        )
    if record:
        emit_line(f"written   {found.letters_recorded} reminders and {found.fees_recorded} fees")
    else:
        emit_line("nothing was written; run again with --record to do the morning")
    return 0
