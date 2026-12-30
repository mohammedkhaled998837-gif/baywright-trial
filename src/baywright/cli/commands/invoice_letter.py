"""The invoice command that writes the reminder letter, without sending it.

Recording a reminder is a fact about the past; this is the words for the next one. The
letter is printed and never sent from here, so the person who signs it reads it first,
and the figures inside come from :mod:`baywright.store.dunning` rather than from the
command, which is why the printed letter and the ledger cannot disagree.
"""

from __future__ import annotations

from pathlib import Path

import click

from baywright.cli.commands.billing import day_from_text
from baywright.cli.commands.invoice import invoice_group
from baywright.cli.context import AppContext
from baywright.cli.options import LIMIT_OPTION
from baywright.cli.render import emit_csv, emit_json, emit_line, render_table
from baywright.iofiles import write_text
from baywright.store import dunning, plans, promises

PROMISE_HEADERS = ("INVOICE", "CUSTOMER", "PROMISED", "STATE", "DAYS LATE")
PLAN_HEADERS = ("PART", "ON", "AMOUNT")


def save_letter(path: Path, letter: dunning.Letter) -> None:
    """Write one drafted letter to a file, subject line and all, ready to paste."""
    write_text(path, f"Subject: {letter.subject}\n\n{letter.body}")


def letter_dict(letter: dunning.Letter) -> dict[str, object]:
    """One letter as a JSON-ready mapping."""
    return {
        "invoice": letter.number,
        "customer": letter.customer,
        "customer_name": letter.customer_name,
        "currency": letter.currency,
        "open": letter.open.format(),
        "due_on": None if letter.due_on is None else letter.due_on.isoformat(),
        "days_overdue": letter.days_overdue,
        "tone": letter.tone,
        "last_reminded_on": (
            None if letter.last_reminded_on is None else letter.last_reminded_on.isoformat()
        ),
        "subject": letter.subject,
        "body": letter.body,
    }


@invoice_group.command("letter")
@click.argument("number")
@click.option(
    "--tone",
    type=click.Choice(dunning.TONE_CHOICES),
    default=dunning.AUTO,
    show_default=True,
    help="How hard the letter asks; auto is firm once a promise has been missed.",
)
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Day to measure lateness from, YYYY-MM-DD. Default: today.",
)
@click.option(
    "--save",
    "save_path",
    default=None,
    type=click.Path(dir_okay=False, path_type=Path),
    help="Write the letter to this file, ready to paste into a mail.",
)
@click.pass_obj
def letter_command(
    app: AppContext, number: str, tone: str, as_of: str | None, save_path: Path | None
) -> int:
    """Draft the reminder letter for an invoice, ready to send."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    letter = app.read(dunning.draft, number=number, as_of=day, tone=tone)
    if save_path is not None:
        save_letter(save_path, letter)
        if not app.json_output:
            emit_line(f"wrote the letter for {letter.number} to {save_path}")
            return 0
    if app.json_output:
        emit_json(letter_dict(letter))
        return 0
    emit_line(f"Subject: {letter.subject}")
    emit_line("")
    for line in letter.body.splitlines():
        emit_line(line)
    return 0


@invoice_group.command("chase")
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Day to judge the chase by, YYYY-MM-DD. Default: today.",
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
    "--tone",
    type=click.Choice(dunning.TONE_CHOICES),
    default=dunning.AUTO,
    show_default=True,
    help="How hard every letter in the batch asks; auto is per customer.",
)
@click.option(
    "--record",
    "record",
    is_flag=True,
    help="Also log a reminder against each bill the letters were written for.",
)
@click.option("--customer", default=None, help="Only this partner's bills.")
@click.option(
    "--save-dir",
    "save_dir",
    default=None,
    type=click.Path(file_okay=False, path_type=Path),
    help="Write every letter in the batch into this directory, one file per bill.",
)
@click.pass_obj
def chase_command(
    app: AppContext,
    as_of: str | None,
    within_days: int,
    tone: str,
    record: bool,
    customer: str | None,
    save_dir: Path | None,
) -> int:
    """Draft the letters for every bill that needs chasing today, or log them too."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    run = app.write(
        dunning.chase,
        as_of=day,
        within_days=within_days,
        tone=tone,
        record=record,
        customer=customer,
    )
    if save_dir is not None:
        save_dir.mkdir(parents=True, exist_ok=True)
        for letter in run.letters:
            save_letter(save_dir / f"{letter.number}.txt", letter)
        if not app.json_output:
            emit_line(f"wrote {len(run.letters)} letters into {save_dir}")
            return 0
    if app.json_output:
        emit_json(
            {
                "as_of": run.as_of.isoformat(),
                "within_days": run.within_days,
                "tone": run.tone,
                "recorded": run.recorded,
                "letters": [letter_dict(letter) for letter in run.letters],
            }
        )
        return 0
    if not run.letters:
        emit_line(
            f"nothing to chase as of {run.as_of.isoformat()}: every bill has been asked about"
        )
        return 0
    verb = "wrote and logged" if record else "wrote"
    emit_line(f"{verb} {len(run.letters)} letters, {run.tone}, as of {run.as_of.isoformat()}")
    for letter in run.letters:
        emit_line(f"  {letter.number} {letter.customer_name}: {letter.subject}")
    return 0


@invoice_group.command("promise")
@click.argument("number")
@click.option(
    "--on",
    "promised_on",
    required=True,
    help="Day the customer said the money arrives, YYYY-MM-DD.",
)
@click.option("--note", default=None, help="What was said, or who said it.")
@click.pass_obj
def promise_command(app: AppContext, number: str, promised_on: str, note: str | None) -> int:
    """Record the day a customer said this invoice would be paid."""
    promise = app.write(
        promises.record,
        number=number,
        promised_on=day_from_text(promised_on, field="on"),
        note=note,
    )
    if app.json_output:
        emit_json(promise_dict(promise))
        return 0
    emit_line(
        f"{promise.invoice_number} promised for {promise.promised_on.isoformat()}"
        + (f": {promise.note}" if promise.note else "")
    )
    return 0


@invoice_group.command("promises")
@click.argument("number", required=False)
@LIMIT_OPTION
@click.option(
    "--as-of",
    "as_of",
    default=None,
    help="Day to judge the promises by, YYYY-MM-DD. Default: today.",
)
@click.option("--customer", default=None, help="Only this partner's promises.")
@click.option("--broken", "broken_only", is_flag=True, help="Only the promises the money missed.")
@click.option(
    "--csv",
    "csv_target",
    default=None,
    help="Write the rows as CSV to this file, or to stdout with -.",
)
@click.pass_obj
def promises_command(
    app: AppContext,
    number: str | None,
    limit: int,
    as_of: str | None,
    customer: str | None,
    broken_only: bool,
    csv_target: str | None,
) -> int:
    """List the promises customers gave, the broken ones first."""
    day = app.clock.now().date() if as_of is None else day_from_text(as_of, field="as-of")
    found = app.read(promises.promises, as_of=day, number=number, customer=customer, limit=limit)
    if broken_only:
        found = [status for status in found if status.broken]
    if csv_target is not None:
        return emit_csv(
            headers=PROMISE_HEADERS,
            rows=[promise_row(status) for status in found],
            target=csv_target,
            label="promises",
        )
    if app.json_output:
        emit_json(
            {
                "as_of": day.isoformat(),
                "customer": customer,
                "broken_only": broken_only,
                "promises": [promise_status_dict(status) for status in found],
            }
        )
        return 0
    if not found:
        emit_line(
            "no promise the money missed"
            if broken_only
            else "no customer has promised a payment day"
        )
        return 0
    emit_line(render_table(PROMISE_HEADERS, [promise_row(status) for status in found]))
    return 0


def promise_dict(promise: promises.Promise) -> dict[str, object]:
    """One promise as a JSON-ready mapping."""
    return {
        "invoice": promise.invoice_number,
        "customer": promise.customer,
        "promised_on": promise.promised_on.isoformat(),
        "noted_at": promise.noted_at,
        "note": promise.note,
    }


def promise_status_dict(status: promises.PromiseStatus) -> dict[str, object]:
    """One judged promise as a JSON-ready mapping."""
    return {
        **promise_dict(status.promise),
        "open": f"{status.open / 100:.2f}",
        "kept": status.kept,
        "broken": status.broken,
        "days_late": status.days_late,
    }


def promise_row(status: promises.PromiseStatus) -> list[str]:
    """One judged promise as a table row."""
    return [
        status.promise.invoice_number,
        status.promise.customer,
        status.promise.promised_on.isoformat(),
        "kept" if status.kept else ("broken" if status.broken else "pending"),
        "" if status.days_late is None else str(status.days_late),
    ]


@invoice_group.command("plan")
@click.argument("number")
@click.option(
    "--parts", type=int, required=True, help="How many instalments to split the balance into."
)
@click.option(
    "--first-on", "first_on", required=True, help="Day of the first instalment, YYYY-MM-DD."
)
@click.option(
    "--every-days",
    "every_days",
    type=int,
    default=30,
    show_default=True,
    help="Days between instalments.",
)
@click.option(
    "--record",
    "record",
    is_flag=True,
    help="Record every instalment as a promise instead of only showing the plan.",
)
@click.pass_obj
def plan_command(
    app: AppContext,
    number: str,
    parts: int,
    first_on: str,
    every_days: int,
    record: bool,
) -> int:
    """Split a bill into dated instalments, or record them as promises."""
    day = day_from_text(first_on, field="first-on")
    if record:
        app.write(
            plans.record,
            number=number,
            parts=parts,
            first_on=day,
            every_days=every_days,
        )
    found = app.read(plans.quote, number=number, parts=parts, first_on=day, every_days=every_days)
    if app.json_output:
        emit_json(
            {
                "invoice": number,
                "parts": parts,
                "every_days": every_days,
                "recorded": record,
                "instalments": [
                    {
                        "part": entry.part,
                        "on": entry.on.isoformat(),
                        "amount": entry.amount.format(),
                    }
                    for entry in found
                ],
            }
        )
        return 0
    emit_line(
        f"{number} in {len(found)} parts, {every_days} days apart"
        + (", recorded as promises" if record else "")
    )
    emit_line(
        render_table(
            PLAN_HEADERS,
            [[str(entry.part), entry.on.isoformat(), entry.amount.format()] for entry in found],
        )
    )
    return 0
