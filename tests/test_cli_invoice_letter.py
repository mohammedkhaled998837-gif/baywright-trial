"""The reminder letter: what a late bill says when someone finally writes to the customer."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke, seed_open_order

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()
TERMS_DAYS = 7
DUE = TODAY + timedelta(days=TERMS_DAYS)
LATER = (TODAY + timedelta(days=TERMS_DAYS * 2)).isoformat()


def price_a_period(invoke: Invoke) -> None:
    """A shelf, a receipt, a shipment, and both billing runs for one period."""
    seed_open_order(invoke)
    invoke("billing", "rate", "set", "--kind", "pick", "--rate", "1.00", "--from", YESTERDAY)
    invoke("handling", "rate", "set", "--kind", "receipt", "--rate", "0.10", "--from", YESTERDAY)
    invoke("handling", "rate", "set", "--kind", "shipment", "--rate", "0.50", "--from", YESTERDAY)
    invoke("billing", "run", "--from", YESTERDAY, "--to", TOMORROW)
    invoke("pick", "SO-1")
    invoke("pack", "SO-1")
    invoke("ship", "SO-1")
    invoke("handling", "run", "--from", YESTERDAY, "--to", TOMORROW)


def an_invoice(invoke: Invoke, *, terms: int | None = None) -> dict[str, object]:
    """Issue INV-1 for the priced period, optionally on agreed payment terms."""
    price_a_period(invoke)
    if terms is not None:
        invoke("partner", "terms", "CUS-1", "--days", str(terms))
    arguments = [
        "--json",
        "invoice",
        "issue",
        "--number",
        "INV-1",
        "--customer",
        "CUS-1",
        "--from",
        YESTERDAY,
        "--to",
        TOMORROW,
    ]
    issued = json.loads(invoke(*arguments).stdout)
    assert isinstance(issued, dict)
    return issued


def test_a_letter_states_the_open_money_and_how_late_it_is(invoke: Invoke) -> None:
    issued = an_invoice(invoke, terms=TERMS_DAYS)
    printed = invoke("invoice", "letter", "INV-1", "--as-of", LATER)
    assert printed.exit_code == 0
    assert f"Invoice INV-1: {issued['total']} USD due {DUE.isoformat()}" in printed.stdout
    assert "7 days ago" in printed.stdout
    assert "Dear " in printed.stdout


def test_a_firm_letter_asks_for_the_money_within_a_week(invoke: Invoke) -> None:
    an_invoice(invoke, terms=TERMS_DAYS)
    printed = invoke("invoice", "letter", "INV-1", "--tone", "firm", "--as-of", LATER)
    assert printed.exit_code == 0
    assert "7 days past that date" in printed.stdout
    assert "within the next seven days" in printed.stdout
    assert "please ignore this note" not in printed.stdout


def test_a_bill_with_no_agreed_date_is_not_called_late(invoke: Invoke) -> None:
    an_invoice(invoke)
    letter = json.loads(invoke("--json", "invoice", "letter", "INV-1", "--as-of", LATER).stdout)
    assert letter["due_on"] is None
    assert letter["days_overdue"] == 0
    assert "still open" in str(letter["subject"])
    assert "days ago" not in str(letter["body"])


def test_the_second_letter_says_it_is_a_follow_up(invoke: Invoke) -> None:
    an_invoice(invoke, terms=TERMS_DAYS)
    invoke("invoice", "remind", "INV-1", "--note", "asked by phone")
    letter = json.loads(invoke("--json", "invoice", "letter", "INV-1", "--as-of", LATER).stdout)
    assert letter["last_reminded_on"] == TODAY.isoformat()
    assert f"follow-up to our note of {TODAY.isoformat()}" in str(letter["body"])


def test_a_bill_that_owes_nothing_gets_no_letter(invoke: Invoke) -> None:
    issued = an_invoice(invoke, terms=TERMS_DAYS)
    invoke("invoice", "pay", "INV-1", "--amount", str(issued["total"]))
    refused = invoke("invoice", "letter", "INV-1")
    assert refused.exit_code == 1
    assert "owes nothing" in refused.stderr


def test_a_disputed_bill_is_not_chased(invoke: Invoke) -> None:
    an_invoice(invoke, terms=TERMS_DAYS)
    invoke("invoice", "dispute", "INV-1", "--reason", "the rate is wrong")
    refused = invoke("invoice", "letter", "INV-1")
    assert refused.exit_code == 1
    assert "disputed" in refused.stderr


def test_a_firm_letter_says_when_no_date_was_agreed(invoke: Invoke) -> None:
    an_invoice(invoke)
    letter = json.loads(invoke("--json", "invoice", "letter", "INV-1", "--tone", "firm").stdout)
    assert "no agreed payment date" in str(letter["body"])
    assert "seven days" in str(letter["body"])


def test_a_void_bill_gets_no_letter(invoke: Invoke) -> None:
    an_invoice(invoke, terms=TERMS_DAYS)
    invoke("invoice", "void", "INV-1", "--reason", "wrong customer")
    refused = invoke("invoice", "letter", "INV-1")
    assert refused.exit_code == 1
    assert "void" in refused.stderr


def test_the_letter_can_be_saved_to_a_file(invoke: Invoke, tmp_path: Path) -> None:
    an_invoice(invoke, terms=TERMS_DAYS)
    target = tmp_path / "letter.txt"
    printed = invoke("invoice", "letter", "INV-1", "--as-of", LATER, "--save", str(target))
    assert printed.exit_code == 0
    assert "wrote the letter for INV-1" in printed.stdout
    text = target.read_text(encoding="utf-8")
    assert text.startswith("Subject: Invoice INV-1:")
    assert "Dear Cafe Nile," in text


def test_the_tone_follows_the_customer_record(invoke: Invoke) -> None:
    """A customer who gave a date and missed it is asked again, harder."""
    an_invoice(invoke, terms=TERMS_DAYS)
    friendly = json.loads(invoke("--json", "invoice", "letter", "INV-1", "--as-of", LATER).stdout)
    assert friendly["tone"] == "friendly"
    assert "please ignore this note" in str(friendly["body"])
    invoke("invoice", "promise", "INV-1", "--on", TOMORROW)
    invoke("invoice", "remind", "INV-1", "--note", "we agreed")
    firm = json.loads(invoke("--json", "invoice", "letter", "INV-1", "--as-of", LATER).stdout)
    assert firm["tone"] == "firm"
    assert "within the next seven days" in str(firm["body"])


def test_an_explicit_tone_still_wins(invoke: Invoke) -> None:
    an_invoice(invoke, terms=TERMS_DAYS)
    invoke("invoice", "promise", "INV-1", "--on", TOMORROW)
    chosen = json.loads(
        invoke(
            "--json", "invoice", "letter", "INV-1", "--tone", "friendly", "--as-of", LATER
        ).stdout
    )
    assert chosen["tone"] == "friendly"
