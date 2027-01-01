"""Charges added after a bill was issued: they raise what is owed, and they say why."""

from __future__ import annotations

import json
from datetime import timedelta
from pathlib import Path

from baywright.clock import FixedClock
from tests.conftest import Invoke, seed_open_order
from tests.desk_day import TODAY

YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def an_invoice(invoke: Invoke, *, terms: int | None = None) -> str:
    """Issue INV-1 for a priced period, optionally on payment terms."""
    seed_open_order(invoke)
    if terms is not None:
        invoke("partner", "terms", "CUS-1", "--days", str(terms))
    invoke("billing", "rate", "set", "--kind", "pick", "--rate", "1.00", "--from", YESTERDAY)
    invoke("handling", "rate", "set", "--kind", "receipt", "--rate", "0.10", "--from", YESTERDAY)
    invoke("handling", "rate", "set", "--kind", "shipment", "--rate", "0.50", "--from", YESTERDAY)
    invoke("billing", "run", "--from", YESTERDAY, "--to", TOMORROW)
    invoke("pick", "SO-1")
    invoke("pack", "SO-1")
    invoke("ship", "SO-1")
    invoke("handling", "run", "--from", YESTERDAY, "--to", TOMORROW)
    issued = json.loads(
        invoke(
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
        ).stdout
    )
    return str(issued["total"])


def test_a_fee_raises_what_the_bill_owes(invoke: Invoke) -> None:
    total = an_invoice(invoke)
    charged = json.loads(
        invoke(
            "--json", "invoice", "fee", "INV-1", "--amount", "25.00", "--reason", "late fee"
        ).stdout
    )
    assert charged["amount"] == "25.00"
    assert charged["reason"] == "late fee"
    assert float(charged["outstanding"]) == round(float(total) + 25.00, 2)


def test_a_fee_reopens_a_bill_that_was_paid(invoke: Invoke) -> None:
    total = an_invoice(invoke)
    invoke("invoice", "pay", "INV-1", "--amount", total)
    invoke("invoice", "fee", "INV-1", "--amount", "10.00", "--reason", "re-delivery")
    shown = json.loads(invoke("--json", "invoice", "show", "INV-1").stdout)
    assert shown["outstanding"] == "10.00"


def test_the_fees_are_listed_with_their_reasons(invoke: Invoke) -> None:
    an_invoice(invoke)
    invoke("invoice", "fee", "INV-1", "--amount", "25.00", "--reason", "late fee")
    listed = json.loads(invoke("--json", "invoice", "fees").stdout)
    assert listed["fees"][0]["reason"] == "late fee"
    printed = invoke("invoice", "fees", "INV-1")
    assert printed.exit_code == 0
    assert "REASON" in printed.stdout
    assert "late fee" in printed.stdout


def test_no_fees_says_so(invoke: Invoke) -> None:
    an_invoice(invoke)
    printed = invoke("invoice", "fees")
    assert printed.exit_code == 0
    assert "no charge has been added" in printed.stdout


def test_a_fee_of_nothing_is_refused(invoke: Invoke) -> None:
    an_invoice(invoke)
    refused = invoke("invoice", "fee", "INV-1", "--amount", "0.00", "--reason", "nothing")
    assert refused.exit_code == 1
    assert "more than nothing" in refused.stderr


def test_a_fee_needs_a_reason(invoke: Invoke) -> None:
    an_invoice(invoke)
    refused = invoke("invoice", "fee", "INV-1", "--amount", "5.00", "--reason", "   ")
    assert refused.exit_code == 1
    assert "needs a reason" in refused.stderr


def test_a_void_bill_takes_no_fee(invoke: Invoke) -> None:
    an_invoice(invoke)
    invoke("invoice", "void", "INV-1", "--reason", "wrong customer")
    refused = invoke("invoice", "fee", "INV-1", "--amount", "5.00", "--reason", "late fee")
    assert refused.exit_code == 1
    assert "void" in refused.stderr


def test_a_fee_before_the_bill_was_issued_is_refused(invoke: Invoke) -> None:
    an_invoice(invoke)
    long_ago = (TODAY - timedelta(days=30)).isoformat()
    refused = invoke(
        "invoice",
        "fee",
        "INV-1",
        "--amount",
        "5.00",
        "--reason",
        "late fee",
        "--charged-on",
        long_ago,
    )
    assert refused.exit_code == 1
    assert "before the bill was issued" in refused.stderr


def test_the_statement_shows_the_charge_and_ends_at_what_is_owed(invoke: Invoke) -> None:
    """A bill that grew after it was sent has to say so on the page a customer reads."""
    total = an_invoice(invoke)
    invoke("invoice", "fee", "INV-1", "--amount", "25.00", "--reason", "late fee")
    result = invoke("--json", "invoice", "statement", "INV-1")
    statement = json.loads(result.stdout)
    entries = statement.get("entries") or []
    assert entries, (result.stdout, result.stderr)
    assert entries[-1]["kind"] == "charge"
    assert entries[-1]["detail"] == "late fee"
    assert float(entries[-1]["balance_after"]) == round(float(total) + 25.00, 2)


def test_a_customer_statement_counts_the_charges_too(invoke: Invoke) -> None:
    total = an_invoice(invoke)
    invoke("invoice", "fee", "INV-1", "--amount", "25.00", "--reason", "late fee")
    statement = json.loads(invoke("--json", "statement", "CUS-1").stdout)
    assert float(statement["outstanding"]) == round(float(total) + 25.00, 2)


def test_the_charges_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    an_invoice(invoke)
    invoke("invoice", "fee", "INV-1", "--amount", "25.00", "--reason", "late fee")
    target = tmp_path / "fees.csv"
    printed = invoke("invoice", "fees", "--csv", str(target))
    assert printed.exit_code == 0
    assert "wrote 1 rows of charges" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "INVOICE,CHARGED ON,AMOUNT,CURRENCY,REASON"
    assert lines[1].endswith(",late fee")


def test_the_invoice_statement_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    total = an_invoice(invoke)
    invoke("invoice", "fee", "INV-1", "--amount", "25.00", "--reason", "late fee")
    target = tmp_path / "statement.csv"
    printed = invoke("invoice", "statement", "INV-1", "--csv", str(target))
    assert printed.exit_code == 0
    assert "wrote 2 rows of statement lines" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "WHEN,KIND,DETAIL,AMOUNT,BALANCE"
    assert lines[1].endswith(f"{total},{total}")


def test_the_customer_statement_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    an_invoice(invoke)
    target = tmp_path / "account.csv"
    printed = invoke("statement", "CUS-1", "--csv", str(target))
    assert printed.exit_code == 0
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "WHEN,KIND,DETAIL,AMOUNT,BALANCE"
    assert "invoice INV-1" in lines[1]


def test_a_charge_can_be_taken_back_and_both_lines_stay(invoke: Invoke, tmp_path: Path) -> None:
    total = an_invoice(invoke)
    invoke("invoice", "fee", "INV-1", "--amount", "25.00", "--reason", "late fee")
    taken = json.loads(
        invoke(
            "--json", "invoice", "uncharge", "INV-1", "--amount", "10.00", "--reason", "waived"
        ).stdout
    )
    assert taken["amount"] == "-10.00"
    assert float(taken["outstanding"]) == round(float(total) + 15.00, 2)
    fees = json.loads(invoke("--json", "invoice", "fees", "INV-1").stdout)["fees"]
    assert len(fees) == 2
    assert any("reversal: waived" in str(fee["reason"]) for fee in fees)


def test_taking_back_more_than_was_charged_is_refused(invoke: Invoke) -> None:
    an_invoice(invoke)
    invoke("invoice", "fee", "INV-1", "--amount", "5.00", "--reason", "late fee")
    refused = invoke("invoice", "uncharge", "INV-1", "--amount", "9.00", "--reason", "waived")
    assert refused.exit_code == 1
    assert "only 5.00 has been charged" in refused.stderr


def test_a_reversal_needs_an_amount_and_a_reason(invoke: Invoke) -> None:
    an_invoice(invoke)
    invoke("invoice", "fee", "INV-1", "--amount", "5.00", "--reason", "late fee")
    nothing = invoke("invoice", "uncharge", "INV-1", "--amount", "0.00", "--reason", "waived")
    assert nothing.exit_code == 1
    assert "more than nothing" in nothing.stderr
    silent = invoke("invoice", "uncharge", "INV-1", "--amount", "1.00", "--reason", "  ")
    assert silent.exit_code == 1
    assert "needs a reason" in silent.stderr


def test_a_reversal_before_the_bill_was_issued_is_refused(invoke: Invoke) -> None:
    an_invoice(invoke)
    invoke("invoice", "fee", "INV-1", "--amount", "5.00", "--reason", "late fee")
    long_ago = (TODAY - timedelta(days=30)).isoformat()
    refused = invoke(
        "invoice",
        "uncharge",
        "INV-1",
        "--amount",
        "5.00",
        "--reason",
        "waived",
        "--reversed-on",
        long_ago,
    )
    assert refused.exit_code == 1
    assert "before the bill was issued" in refused.stderr


def test_the_write_off_candidates_can_be_given_up_in_one_pass(
    invoke: Invoke, desk_clock: FixedClock
) -> None:
    total = an_invoice(invoke, terms=7)
    later = (TODAY + timedelta(days=120)).isoformat()
    shown = json.loads(
        invoke(
            "--json",
            "invoice",
            "write-off-candidates",
            "--older-than",
            "30",
            "--as-of",
            later,
            "--reason",
            "no answer for four months",
        ).stdout
    )
    assert shown["written"] == 0
    assert json.loads(invoke("--json", "invoice", "show", "INV-1").stdout)["outstanding"] == total
    desk_clock.advance(days=120)
    recorded = invoke(
        "--json",
        "invoice",
        "write-off-candidates",
        "--older-than",
        "30",
        "--as-of",
        later,
        "--reason",
        "no answer for four months",
        "--record",
    )
    written = json.loads(recorded.stdout)
    assert written["written"] == 1
    assert json.loads(invoke("--json", "invoice", "show", "INV-1").stdout)["outstanding"] == "0.00"


def test_nothing_old_enough_says_so(invoke: Invoke) -> None:
    an_invoice(invoke, terms=7)
    printed = invoke("invoice", "write-off-candidates", "--older-than", "30", "--reason", "gone")
    assert printed.exit_code == 0
    assert "no late bill is that old" in printed.stdout


def test_the_batch_says_what_it_wrote_in_text(invoke: Invoke, desk_clock: FixedClock) -> None:
    an_invoice(invoke, terms=7)
    later = (TODAY + timedelta(days=120)).isoformat()
    desk_clock.advance(days=120)
    printed = invoke(
        "invoice",
        "write-off-candidates",
        "--older-than",
        "30",
        "--as-of",
        later,
        "--reason",
        "no answer",
        "--record",
    )
    assert printed.exit_code == 0
    assert "wrote off 1 bills" in printed.stdout
    listed = invoke(
        "invoice",
        "write-off-candidates",
        "--older-than",
        "30",
        "--as-of",
        later,
        "--reason",
        "no answer",
    )
    assert "no late bill is that old" in listed.stdout


def test_one_credit_can_be_taken_off_several_bills(invoke: Invoke) -> None:
    total = an_invoice(invoke)
    invoke(
        "invoice",
        "issue",
        "--number",
        "INV-2",
        "--customer",
        "CUS-1",
        "--from",
        YESTERDAY,
        "--to",
        TOMORROW,
    )
    half = f"{float(total) / 2:.2f}"
    written = json.loads(
        invoke(
            "--json",
            "invoice",
            "credit-batch",
            "--customer",
            "CUS-1",
            "--amount",
            half,
            "--reason",
            "rates were renegotiated",
        ).stdout
    )
    assert written["count"] >= 1
    assert written["applied"][0]["invoice"] == "INV-1"


def test_a_credit_bigger_than_the_open_balance_is_refused(invoke: Invoke) -> None:
    an_invoice(invoke)
    refused = invoke(
        "invoice",
        "credit-batch",
        "--customer",
        "CUS-1",
        "--amount",
        "999999.00",
        "--reason",
        "typo",
    )
    assert refused.exit_code == 1
    assert "bigger than the open balance" in refused.stderr


def test_a_customer_who_owes_nothing_takes_no_credit(invoke: Invoke) -> None:
    an_invoice(invoke)
    invoke("invoice", "credit-batch", "--customer", "CUS-9", "--amount", "10.00", "--reason", "x")
    printed = invoke(
        "invoice", "credit-batch", "--customer", "CUS-9", "--amount", "10.00", "--reason", "x"
    )
    assert printed.exit_code == 1
    assert "owes nothing" in printed.stderr


def test_the_credit_batch_says_what_it_took_off(invoke: Invoke) -> None:
    total = an_invoice(invoke)
    # Half the bill rather than a fixed amount: the storage charge moves with the hour the
    # period is priced at, so a hard-coded figure is a bill that is only sometimes big enough.
    taken = round(float(total) * 100 // 2)
    printed = invoke(
        "invoice",
        "credit-batch",
        "--customer",
        "CUS-1",
        "--amount",
        f"{taken / 100:.2f}",
        "--reason",
        "goodwill",
    )
    assert printed.exit_code == 0
    assert f"{taken / 100:.2f} credited across 1 invoices for CUS-1" in printed.stdout
