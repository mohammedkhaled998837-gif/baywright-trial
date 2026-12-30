"""Invoices: one numbered bill for a period, built from the charges already stored."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from tests.conftest import Invoke, seed_open_order

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def price_a_period(invoke: Invoke) -> None:
    """A shelf, a receipt, a shipment, and both billing runs for one period."""
    seed_open_order(invoke)
    invoke("billing", "rate", "set", "--kind", "pick", "--rate", "1.00", "--from", YESTERDAY)
    # The handling rates are deliberately large next to the storage charge: storage is priced in
    # unit-days, which move with the hour the period is priced at, so a bill whose money is mostly
    # storage is a bill whose total changes during the day and breaks every fixed amount in a test.
    invoke("handling", "rate", "set", "--kind", "receipt", "--rate", "1.00", "--from", YESTERDAY)
    invoke("handling", "rate", "set", "--kind", "shipment", "--rate", "2.00", "--from", YESTERDAY)
    invoke("billing", "run", "--from", YESTERDAY, "--to", TOMORROW)
    invoke("pick", "SO-1")
    invoke("pack", "SO-1")
    invoke("ship", "SO-1")
    invoke("handling", "run", "--from", YESTERDAY, "--to", TOMORROW)


def test_an_invoice_collects_both_kinds_of_charge(invoke: Invoke) -> None:
    price_a_period(invoke)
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
    assert issued["number"] == "INV-1"
    sources = {line["source"] for line in issued["lines"]}
    assert sources == {"storage", "handling"}
    total = sum(float(line["amount"]) for line in issued["lines"])
    assert float(issued["total"]) == round(total, 2)


def test_an_invoice_can_be_shown_with_its_lines(invoke: Invoke) -> None:
    price_a_period(invoke)
    invoke(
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
    )
    shown = json.loads(invoke("--json", "invoice", "show", "INV-1").stdout)
    assert shown["count"] == len(shown["lines"]) >= 2
    assert shown["currency"] == "USD"


def test_a_period_is_invoiced_once(invoke: Invoke) -> None:
    price_a_period(invoke)
    invoke(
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
    )
    again = invoke(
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
    assert again.exit_code == 1
    assert "already invoiced" in again.stderr


def test_an_empty_period_cannot_be_invoiced(invoke: Invoke) -> None:
    invoke("init")
    invoke("partner", "add", "--code", "CUS-1", "--name", "Cafe Nile", "--role", "customer")
    long_ago = (TODAY - timedelta(days=60)).isoformat()
    before = (TODAY - timedelta(days=59)).isoformat()
    result = invoke(
        "invoice",
        "issue",
        "--number",
        "INV-1",
        "--customer",
        "CUS-1",
        "--from",
        long_ago,
        "--to",
        before,
    )
    assert result.exit_code == 1
    assert "nothing to invoice" in result.stderr


def test_the_invoice_list_names_the_period_and_the_total(invoke: Invoke) -> None:
    price_a_period(invoke)
    invoke(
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
    )
    listed = json.loads(invoke("--json", "invoice", "list").stdout)
    assert listed["count"] == 1
    assert listed["invoices"][0]["number"] == "INV-1"
    assert listed["invoices"][0]["period_start"] == YESTERDAY


def test_tax_is_charged_on_the_charges_and_kept_on_the_bill(invoke: Invoke) -> None:
    """The subtotal, the rate and the tax are all on the bill, so it can be checked."""
    price_a_period(invoke)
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
            "--tax-percent",
            "14",
        ).stdout
    )
    assert issued["tax_basis_points"] == 1400
    subtotal = round(float(issued["subtotal"]) * 100)
    expected_tax = (subtotal * 1400 + 5000) // 10000
    assert round(float(issued["tax"]) * 100) == expected_tax
    assert round(float(issued["total"]) * 100) == subtotal + expected_tax


def test_a_percentage_with_decimals_is_exact(invoke: Invoke) -> None:
    """7.25% is 725 basis points, not a float that drifts."""
    price_a_period(invoke)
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
            "--tax-percent",
            "7.25",
        ).stdout
    )
    assert issued["tax_basis_points"] == 725


def test_a_tax_rate_outside_zero_to_a_hundred_is_refused(invoke: Invoke) -> None:
    price_a_period(invoke)
    for bad in ("140", "-1", "lots"):
        result = invoke(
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
            "--tax-percent",
            bad,
        )
        assert result.exit_code != 0, bad
        assert "tax percent" in result.stderr


def test_the_list_and_the_show_agree_on_how_many_lines_a_bill_has(invoke: Invoke) -> None:
    """A count on the list that disagrees with the bill itself is a wrong number."""
    price_a_period(invoke)
    invoke(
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
    )
    listed = json.loads(invoke("--json", "invoice", "list").stdout)["invoices"][0]
    shown = json.loads(invoke("--json", "invoice", "show", "INV-1").stdout)
    assert listed["count"] == shown["count"] == len(shown["lines"])
    assert listed["count"] > 0


def test_a_payment_reduces_what_the_invoice_owes(invoke: Invoke) -> None:
    """The balance is the total minus the payments, and the payment says so."""
    price_a_period(invoke)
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
    total = round(float(issued["total"]) * 100)
    half = total // 2
    paid = json.loads(
        invoke(
            "--json",
            "invoice",
            "pay",
            "INV-1",
            "--amount",
            f"{half / 100:.2f}",
            "--reference",
            "BANK-1",
        ).stdout
    )
    assert round(float(paid["amount"]) * 100) == half
    assert round(float(paid["outstanding"]) * 100) == total - half
    assert paid["reference"] == "BANK-1"


def test_a_payment_of_more_than_the_balance_is_refused(invoke: Invoke) -> None:
    """Paying too much is a refusal that names the open balance, not a stored credit."""
    price_a_period(invoke)
    invoke(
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
    )
    result = invoke("invoice", "pay", "INV-1", "--amount", "9999.00")
    assert result.exit_code == 1
    assert "more than this invoice still owes" in result.stderr
    assert "is open" in result.stderr


def test_a_payment_of_nothing_is_refused(invoke: Invoke) -> None:
    """Zero is not a payment, and storing it would make the balance a puzzle."""
    price_a_period(invoke)
    invoke(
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
    )
    result = invoke("invoice", "pay", "INV-1", "--amount", "0")
    assert result.exit_code == 1
    assert "more than nothing" in result.stderr


def test_a_payment_against_an_invoice_that_does_not_exist_is_refused(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("invoice", "pay", "INV-404", "--amount", "1.00")
    assert result.exit_code == 1
    assert "no invoice has that number" in result.stderr


def test_paying_the_whole_invoice_leaves_nothing_open(invoke: Invoke) -> None:
    """The last payment closes the bill exactly, with no rounding left over."""
    price_a_period(invoke)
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
    total = float(issued["total"])
    paid = json.loads(
        invoke("--json", "invoice", "pay", "INV-1", "--amount", f"{total:.2f}").stdout
    )
    assert float(paid["outstanding"]) == 0


def test_the_payments_list_names_the_invoice_and_the_reference(invoke: Invoke) -> None:
    """Money that came in is listed with the invoice it settles and its reference."""
    price_a_period(invoke)
    invoke(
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
    )
    invoke("invoice", "pay", "INV-1", "--amount", "0.10", "--reference", "BANK-7")
    listed = json.loads(invoke("--json", "invoice", "payments").stdout)
    assert listed["count"] == 1
    assert listed["payments"][0]["invoice"] == "INV-1"
    assert listed["payments"][0]["reference"] == "BANK-7"


def test_the_payments_list_can_be_narrowed_to_one_invoice(invoke: Invoke) -> None:
    price_a_period(invoke)
    invoke(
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
    )
    invoke("invoice", "pay", "INV-1", "--amount", "0.10")
    assert json.loads(invoke("--json", "invoice", "payments", "INV-1").stdout)["count"] == 1
    assert json.loads(invoke("--json", "invoice", "payments", "INV-2").stdout)["count"] == 0


def test_an_invoice_with_no_payments_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("invoice", "payments")
    assert result.exit_code == 0
    assert "no payments" in result.stdout


def test_showing_an_invoice_reports_what_is_paid_and_open(invoke: Invoke) -> None:
    price_a_period(invoke)
    invoke(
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
    )
    invoke("invoice", "pay", "INV-1", "--amount", "0.10")
    shown = invoke("invoice", "show", "INV-1")
    assert shown.exit_code == 0
    assert "paid 0.10" in shown.stdout
    assert "open " in shown.stdout


def test_a_credit_note_reduces_what_the_invoice_owes(invoke: Invoke) -> None:
    """A credit is the other way a balance moves, and it carries its reason."""
    price_a_period(invoke)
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
    total = round(float(issued["total"]) * 100)
    # Half the bill rather than a fixed amount: the storage charge moves with the hour the
    # period is priced at, so a hard-coded figure is a bill that is only sometimes big enough.
    taken = total // 2
    credited = json.loads(
        invoke(
            "--json",
            "invoice",
            "credit",
            "INV-1",
            "--amount",
            f"{taken / 100:.2f}",
            "--reason",
            "rate corrected",
        ).stdout
    )
    assert credited["invoice"] == "INV-1"
    assert credited["amount"] == f"{taken / 100:.2f}"
    assert credited["reason"] == "rate corrected"
    assert round(float(credited["outstanding"]) * 100) == total - taken


def test_a_credit_of_more_than_the_balance_is_refused(invoke: Invoke) -> None:
    """A credit cannot take off what was never owed, or the invoice owes money."""
    price_a_period(invoke)
    invoke(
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
    )
    result = invoke("invoice", "credit", "INV-1", "--amount", "9999.00", "--reason", "typo")
    assert result.exit_code == 1
    assert "more than this invoice still owes" in result.stderr
    assert "is open" in result.stderr


def test_a_credit_of_nothing_is_refused(invoke: Invoke) -> None:
    price_a_period(invoke)
    invoke(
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
    )
    result = invoke("invoice", "credit", "INV-1", "--amount", "0", "--reason", "typo")
    assert result.exit_code == 1
    assert "more than nothing" in result.stderr


def test_a_credit_without_a_reason_is_refused(invoke: Invoke) -> None:
    """The reason is the point of the row: a silent credit answers no question."""
    price_a_period(invoke)
    invoke(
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
    )
    result = invoke("invoice", "credit", "INV-1", "--amount", "1.00", "--reason", "   ")
    assert result.exit_code == 1
    assert "needs a reason" in result.stderr


def test_a_payment_and_a_credit_together_close_the_invoice(invoke: Invoke) -> None:
    """Both move the same balance, so the last of either closes it exactly."""
    price_a_period(invoke)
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
    total = round(float(issued["total"]) * 100)
    credited = total // 3
    invoke(
        "invoice", "credit", "INV-1", "--amount", f"{credited / 100:.2f}", "--reason", "goodwill"
    )
    paid = json.loads(
        invoke(
            "--json",
            "invoice",
            "pay",
            "INV-1",
            "--amount",
            f"{(total - credited) / 100:.2f}",
        ).stdout
    )
    assert paid["outstanding"] == "0.00"
    again = invoke("invoice", "pay", "INV-1", "--amount", "0.01")
    assert again.exit_code == 1


def test_the_credits_list_names_the_reason_and_can_be_narrowed(invoke: Invoke) -> None:
    price_a_period(invoke)
    invoke(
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
    )
    invoke("invoice", "credit", "INV-1", "--amount", "1.00", "--reason", "damaged pallet")
    listed = json.loads(invoke("--json", "invoice", "credits", "INV-1").stdout)
    assert [credit["reason"] for credit in listed["credits"]] == ["damaged pallet"]
    assert json.loads(invoke("--json", "invoice", "credits").stdout)["credits"]


def test_an_invoice_with_no_credits_says_so(invoke: Invoke) -> None:
    invoke("init")
    assert "no credits" in invoke("invoice", "credits").stdout


def test_showing_an_invoice_names_what_was_credited_and_what_is_open(invoke: Invoke) -> None:
    """A bill read back has to answer both questions: what came in, what came off."""
    price_a_period(invoke)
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
    total = round(float(issued["total"]) * 100)
    invoke("invoice", "credit", "INV-1", "--amount", "2.50", "--reason", "late delivery")
    invoke("invoice", "pay", "INV-1", "--amount", "1.00")
    shown = json.loads(invoke("--json", "invoice", "show", "INV-1").stdout)
    assert shown["paid"] == "1.00"
    assert shown["credited"] == "2.50"
    assert round(float(shown["outstanding"]) * 100) == total - 100 - 250
    text = invoke("invoice", "show", "INV-1").stdout
    assert "credited 2.50" in text


def test_the_aging_report_puts_an_unpaid_invoice_in_the_first_band(invoke: Invoke) -> None:
    """A bill issued today is not late, and the report says so without calling it late."""
    price_a_period(invoke)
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
    report = json.loads(invoke("--json", "report", "aging").stdout)
    assert report["count"] == 1
    assert report["invoices"][0]["number"] == "INV-1"
    assert report["invoices"][0]["days_open"] == 0
    assert report["open"] == issued["total"]
    first = next(band for band in report["buckets"] if band["bucket"] == "0-30")
    assert first["count"] == 1


def test_aging_to_a_later_day_moves_the_invoice_into_the_next_band(invoke: Invoke) -> None:
    """The band is a fact about the calendar, so a fixed day gives a fixed answer."""
    price_a_period(invoke)
    invoke(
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
    )
    issued_on = datetime.now(tz=timezone.utc).date()
    later = (issued_on + timedelta(days=45)).isoformat()
    report = json.loads(invoke("--json", "report", "aging", "--as-of", later).stdout)
    assert report["invoices"][0]["days_open"] == 45
    bands = {band["bucket"]: band["count"] for band in report["buckets"]}
    assert bands == {"0-30": 0, "31-60": 1, "61-90": 0, "90+": 0}


def test_a_paid_invoice_is_not_aged_and_a_partly_paid_one_is_aged_for_the_rest(
    invoke: Invoke,
) -> None:
    """A closed invoice is not a debt; an open one is a debt for what is left."""
    price_a_period(invoke)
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
    total = round(float(issued["total"]) * 100)
    invoke("invoice", "pay", "INV-1", "--amount", f"{total / 100:.2f}")
    assert "no invoice owes anything" in invoke("report", "aging").stdout


def test_aging_shows_only_what_is_left_after_a_payment(invoke: Invoke) -> None:
    price_a_period(invoke)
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
    total = round(float(issued["total"]) * 100)
    invoke("invoice", "pay", "INV-1", "--amount", "1.00")
    report = json.loads(invoke("--json", "report", "aging").stdout)
    assert round(float(report["open"]) * 100) == total - 100


def test_aging_with_no_invoices_says_so(invoke: Invoke) -> None:
    invoke("init")
    assert "no invoice owes anything" in invoke("report", "aging").stdout


def test_a_write_off_closes_the_invoice_and_leaves_the_aging_report(invoke: Invoke) -> None:
    """A debt that will not be collected is a loss, and the report stops ageing it."""
    price_a_period(invoke)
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
    written = json.loads(
        invoke(
            "--json",
            "invoice",
            "write-off",
            "INV-1",
            "--reason",
            "customer insolvent",
        ).stdout
    )
    assert written["amount"] == issued["total"]
    assert written["reason"] == "customer insolvent"
    assert written["outstanding"] == "0.00"
    assert "no invoice owes anything" in invoke("report", "aging").stdout


def test_a_write_off_takes_the_balance_after_a_payment_not_the_total(invoke: Invoke) -> None:
    """Writing off the total after money arrived would record a loss twice."""
    price_a_period(invoke)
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
    total = round(float(issued["total"]) * 100)
    invoke("invoice", "pay", "INV-1", "--amount", "5.00")
    written = json.loads(
        invoke("--json", "invoice", "write-off", "INV-1", "--reason", "gone quiet").stdout
    )
    assert round(float(written["amount"]) * 100) == total - 500


def test_a_write_off_on_an_invoice_that_owes_nothing_is_refused(invoke: Invoke) -> None:
    """Zero is not a loss, and a zero row would make the ledger unreadable."""
    price_a_period(invoke)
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
    total = round(float(issued["total"]) * 100)
    invoke("invoice", "pay", "INV-1", "--amount", f"{total / 100:.2f}")
    result = invoke("invoice", "write-off", "INV-1", "--reason", "gone quiet")
    assert result.exit_code == 1
    assert "owes nothing to write off" in result.stderr


def test_a_write_off_without_a_reason_is_refused(invoke: Invoke) -> None:
    price_a_period(invoke)
    invoke(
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
    )
    result = invoke("invoice", "write-off", "INV-1", "--reason", "  ")
    assert result.exit_code == 1
    assert "needs a reason" in result.stderr


def test_the_write_offs_list_names_the_reason_and_the_invoice(invoke: Invoke) -> None:
    price_a_period(invoke)
    invoke(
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
    )
    invoke("invoice", "write-off", "INV-1", "--reason", "customer insolvent")
    listed = json.loads(invoke("--json", "invoice", "write-offs").stdout)
    assert [entry["reason"] for entry in listed["write_offs"]] == ["customer insolvent"]
    assert listed["write_offs"][0]["invoice"] == "INV-1"


def test_showing_an_invoice_names_what_was_written_off(invoke: Invoke) -> None:
    """The line has to account for every way the total moved."""
    price_a_period(invoke)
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
    invoke("invoice", "credit", "INV-1", "--amount", "1.00", "--reason", "late delivery")
    invoke("invoice", "write-off", "INV-1", "--reason", "customer insolvent")
    shown = json.loads(invoke("--json", "invoice", "show", "INV-1").stdout)
    assert shown["credited"] == "1.00"
    assert round((float(shown["written_off"]) + 1.00) * 100) == round(float(issued["total"]) * 100)
    assert shown["outstanding"] == "0.00"
    assert "written off" in invoke("invoice", "show", "INV-1").stdout


def test_the_revenue_report_says_what_came_in_against_each_month(invoke: Invoke) -> None:
    """The row is the month of the invoice, and every figure in it comes from it."""
    price_a_period(invoke)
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
    total = round(float(issued["total"]) * 100)
    invoke("invoice", "credit", "INV-1", "--amount", "1.00", "--reason", "late delivery")
    invoke("invoice", "pay", "INV-1", "--amount", "2.00")
    report = json.loads(invoke("--json", "report", "revenue").stdout)
    assert report["count"] == 1
    month = report["months"][0]
    assert month["month"] == issued["period_start"][:7]
    assert round(float(month["invoiced"]) * 100) == total
    assert month["paid"] == "2.00"
    assert month["credited"] == "1.00"
    assert month["written_off"] == "0.00"
    assert round(float(month["open"]) * 100) == total - 300


def test_a_written_off_month_shows_the_loss_and_no_open_balance(invoke: Invoke) -> None:
    """A loss has to be visible as a loss, not as an invoice that is still open."""
    price_a_period(invoke)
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
    invoke("invoice", "write-off", "INV-1", "--reason", "customer insolvent")
    month = json.loads(invoke("--json", "report", "revenue").stdout)["months"][0]
    assert month["written_off"] == issued["total"]
    assert month["open"] == "0.00"
    assert "WRITTEN OFF" in invoke("report", "revenue").stdout


def test_the_revenue_report_can_start_from_a_month(invoke: Invoke) -> None:
    price_a_period(invoke)
    invoke(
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
    )
    month = datetime.now(tz=timezone.utc).strftime("%Y-%m")
    assert json.loads(invoke("--json", "report", "revenue", "--since", month).stdout)["count"] == 1
    assert (
        json.loads(invoke("--json", "report", "revenue", "--since", "2099-01").stdout)["count"] == 0
    )


def test_the_revenue_report_with_no_invoices_says_so(invoke: Invoke) -> None:
    invoke("init")
    assert "no invoices have been issued" in invoke("report", "revenue").stdout


def test_a_void_invoice_stops_counting_everywhere(invoke: Invoke) -> None:
    """A bill issued in error was never owed and never revenue, and stays readable."""
    price_a_period(invoke)
    invoke(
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
    )
    voided = json.loads(
        invoke("--json", "invoice", "void", "INV-1", "--reason", "billed twice").stdout
    )
    assert voided["number"] == "INV-1"
    assert voided["void_reason"] == "billed twice"
    assert voided["voided_at"]
    assert "no invoice owes anything" in invoke("report", "aging").stdout
    assert "no invoices have been issued" in invoke("report", "revenue").stdout
    shown = invoke("invoice", "show", "INV-1").stdout
    assert "is void since" in shown
    assert "billed twice" in shown


def test_a_void_invoice_cannot_be_paid(invoke: Invoke) -> None:
    """Nothing is owed on it, so a payment against it would be money on a void bill."""
    price_a_period(invoke)
    invoke(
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
    )
    invoke("invoice", "void", "INV-1", "--reason", "billed twice")
    result = invoke("invoice", "pay", "INV-1", "--amount", "1.00")
    assert result.exit_code == 1
    assert "this invoice is void" in result.stderr
    assert "billed twice" in result.stderr


def test_an_invoice_with_money_against_it_cannot_be_voided(invoke: Invoke) -> None:
    """Voiding it would hide a payment, so the refusal names the right tool."""
    price_a_period(invoke)
    invoke(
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
    )
    invoke("invoice", "pay", "INV-1", "--amount", "1.00")
    result = invoke("invoice", "void", "INV-1", "--reason", "billed twice")
    assert result.exit_code == 1
    assert "credit or write it off instead" in result.stderr


def test_voiding_twice_is_refused_and_a_void_needs_a_reason(invoke: Invoke) -> None:
    price_a_period(invoke)
    invoke(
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
    )
    assert invoke("invoice", "void", "INV-1", "--reason", "  ").exit_code == 1
    invoke("invoice", "void", "INV-1", "--reason", "billed twice")
    again = invoke("invoice", "void", "INV-1", "--reason", "billed twice")
    assert again.exit_code == 1
    assert "already void" in again.stderr


def test_an_invoice_needs_a_customer_and_names_it(invoke: Invoke) -> None:
    """A bill with no customer is a number with a total; the customer is required."""
    price_a_period(invoke)
    missing = invoke("invoice", "issue", "--number", "INV-1", "--from", YESTERDAY, "--to", TOMORROW)
    assert missing.exit_code == 2
    assert "--customer" in missing.stderr
    unknown = invoke(
        "invoice",
        "issue",
        "--number",
        "INV-1",
        "--customer",
        "NOPE-1",
        "--from",
        YESTERDAY,
        "--to",
        TOMORROW,
    )
    assert unknown.exit_code == 1
    assert "no partner has that code" in unknown.stderr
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
    assert issued["customer"] == "CUS-1"
    listed = json.loads(invoke("--json", "invoice", "list").stdout)
    assert listed["invoices"][0]["customer"] == "CUS-1"


def test_a_partner_who_is_not_a_customer_cannot_be_billed(invoke: Invoke) -> None:
    """The supplier code is the one a tired operator types, so it is refused."""
    price_a_period(invoke)
    result = invoke(
        "invoice",
        "issue",
        "--number",
        "INV-1",
        "--customer",
        "SUP-1",
        "--from",
        YESTERDAY,
        "--to",
        TOMORROW,
    )
    assert result.exit_code == 1
    assert "not a customer" in result.stderr


def test_the_reports_can_be_narrowed_to_one_customer(invoke: Invoke) -> None:
    """What one customer owes is the question a warehouse is actually asked."""
    price_a_period(invoke)
    invoke(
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
    )
    aging = json.loads(invoke("--json", "report", "aging", "--customer", "CUS-1").stdout)
    assert aging["count"] == 1
    assert aging["customer"] == "CUS-1"
    other = json.loads(invoke("--json", "report", "aging", "--customer", "CUS-2").stdout)
    assert other["count"] == 0
    revenue = json.loads(invoke("--json", "report", "revenue", "--customer", "CUS-1").stdout)
    assert revenue["count"] == 1
    assert (
        json.loads(invoke("--json", "report", "revenue", "--customer", "CUS-2").stdout)["count"]
        == 0
    )


def test_the_statement_lists_every_movement_and_ends_at_the_open_balance(invoke: Invoke) -> None:
    """One page answers "why did this change", line by line, with the balance after."""
    price_a_period(invoke)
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
    total = round(float(issued["total"]) * 100)
    invoke("invoice", "pay", "INV-1", "--amount", "3.00", "--reference", "BANK-1")
    invoke("invoice", "credit", "INV-1", "--amount", "2.00", "--reason", "late delivery")
    invoke("invoice", "write-off", "INV-1", "--reason", "customer insolvent")
    statement = json.loads(invoke("--json", "invoice", "statement", "INV-1").stdout)
    kinds = [entry["kind"] for entry in statement["entries"]]
    assert kinds == ["invoice", "payment", "credit", "write-off"]
    assert statement["entries"][0]["balance_after"] == issued["total"]
    assert statement["entries"][1]["detail"] == "BANK-1"
    assert statement["entries"][2]["detail"] == "late delivery"
    assert statement["entries"][3]["detail"] == "customer insolvent"
    assert statement["entries"][-1]["balance_after"] == "0.00"
    assert statement["outstanding"] == "0.00"
    assert statement["customer"] == "CUS-1"
    assert round(float(statement["total"]) * 100) == total
    text = invoke("invoice", "statement", "INV-1").stdout
    assert "BANK-1" in text
    assert "still open" in text


def test_the_statement_balance_is_the_balance_a_payment_is_refused_against(
    invoke: Invoke,
) -> None:
    """The last line and the refusal have to be the same number, or one of them lies."""
    price_a_period(invoke)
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
    total = round(float(issued["total"]) * 100)
    invoke("invoice", "pay", "INV-1", "--amount", "4.00")
    open_now = json.loads(invoke("--json", "invoice", "statement", "INV-1").stdout)["outstanding"]
    assert round(float(open_now) * 100) == total - 400
    refused = invoke("invoice", "pay", "INV-1", "--amount", f"{(total - 300) / 100:.2f}")
    assert refused.exit_code == 1
    assert open_now in refused.stderr


def test_a_void_invoice_statement_is_the_void_and_nothing_else(invoke: Invoke) -> None:
    """Nothing on a void bill is owed, so a running balance of it would be fiction."""
    price_a_period(invoke)
    invoke(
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
    )
    invoke("invoice", "void", "INV-1", "--reason", "billed twice")
    statement = json.loads(invoke("--json", "invoice", "statement", "INV-1").stdout)
    assert [entry["kind"] for entry in statement["entries"]] == ["void"]
    assert statement["entries"][0]["detail"] == "billed twice"
    assert statement["outstanding"] == "0.00"


def test_a_statement_for_an_invoice_that_does_not_exist_is_refused(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("invoice", "statement", "INV-404")
    assert result.exit_code == 1
    assert "no invoice has that number" in result.stderr


def test_a_payment_can_be_recorded_on_the_day_the_money_arrived(invoke: Invoke) -> None:
    """A transfer entered on Monday for Friday's money belongs to Friday."""
    price_a_period(invoke)
    invoke(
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
    )
    paid = json.loads(
        invoke(
            "--json",
            "invoice",
            "pay",
            "INV-1",
            "--amount",
            "1.00",
            "--reference",
            "BANK-9",
            "--paid-on",
            datetime.now(tz=timezone.utc).date().isoformat(),
        ).stdout
    )
    assert paid["paid_at"].startswith(datetime.now(tz=timezone.utc).date().isoformat())
    statement = json.loads(invoke("--json", "invoice", "statement", "INV-1").stdout)
    payment = next(entry for entry in statement["entries"] if entry["kind"] == "payment")
    assert payment["at"].startswith(datetime.now(tz=timezone.utc).date().isoformat())


def test_money_cannot_be_recorded_on_a_day_that_has_not_happened(invoke: Invoke) -> None:
    """A future day would put a figure in a report nobody can act on yet."""
    price_a_period(invoke)
    invoke(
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
    )
    future = (datetime.now(tz=timezone.utc).date() + timedelta(days=5)).isoformat()
    result = invoke("invoice", "pay", "INV-1", "--amount", "1.00", "--paid-on", future)
    assert result.exit_code == 1
    assert "cannot be in the future" in result.stderr
    credited = invoke(
        "invoice", "credit", "INV-1", "--amount", "1.00", "--reason", "x", "--credited-on", future
    )
    assert credited.exit_code == 1
    written = invoke("invoice", "write-off", "INV-1", "--reason", "x", "--written-off-on", future)
    assert written.exit_code == 1


def test_the_invoice_list_can_show_only_what_still_owes(invoke: Invoke) -> None:
    """The list a person chases from: open bills only, and one customer if asked."""
    price_a_period(invoke)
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
    assert json.loads(invoke("--json", "invoice", "list", "--open").stdout)["count"] == 1
    total = round(float(issued["total"]) * 100)
    invoke("invoice", "pay", "INV-1", "--amount", f"{total / 100:.2f}")
    assert json.loads(invoke("--json", "invoice", "list", "--open").stdout)["count"] == 0
    assert json.loads(invoke("--json", "invoice", "list").stdout)["count"] == 1


def test_the_invoice_list_narrows_to_one_customer(invoke: Invoke) -> None:
    price_a_period(invoke)
    invoke("partner", "add", "--code", "CUS-2", "--name", "Other Cafe", "--role", "customer")
    invoke(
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
    )
    mine = json.loads(invoke("--json", "invoice", "list", "--customer", "CUS-1").stdout)
    other = json.loads(invoke("--json", "invoice", "list", "--customer", "CUS-2").stdout)
    assert mine["count"] == 1
    assert other["count"] == 0


def test_money_cannot_be_dated_before_the_invoice_existed(invoke: Invoke) -> None:
    """A bill that did not exist yet cannot have been paid, and the refusal says so."""
    price_a_period(invoke)
    invoke(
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
    )
    result = invoke("invoice", "pay", "INV-1", "--amount", "1.00", "--paid-on", YESTERDAY)
    assert result.exit_code == 1
    assert "before the invoice was issued" in result.stderr


def test_the_invoice_list_shows_what_is_still_open_on_each_bill(invoke: Invoke) -> None:
    """A total without its balance is a number a person has to look up somewhere else."""
    price_a_period(invoke)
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
    total = round(float(issued["total"]) * 100)
    invoke("invoice", "pay", "INV-1", "--amount", "2.00")
    listed = json.loads(invoke("--json", "invoice", "list").stdout)["invoices"][0]
    assert round(float(listed["open"]) * 100) == total - 200
    assert "OPEN" in invoke("invoice", "list").stdout


def test_one_payment_can_be_applied_across_a_customers_open_invoices(invoke: Invoke) -> None:
    """A customer sends one transfer for several bills; the oldest debt is paid first."""
    price_a_period(invoke)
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
    total = round(float(issued["total"]) * 100)
    applied = json.loads(
        invoke(
            "--json",
            "invoice",
            "settle",
            "--customer",
            "CUS-1",
            "--amount",
            f"{total / 2 / 100:.2f}",
            "--reference",
            "BANK-1",
        ).stdout
    )
    assert applied["count"] == 1
    assert applied["applied"][0]["invoice"] == "INV-1"
    assert applied["applied"][0]["amount"] == f"{total / 2 / 100:.2f}"
    assert applied["reference"] == "BANK-1"
    statement = json.loads(invoke("--json", "invoice", "statement", "INV-1").stdout)
    paid_cents = round(float(applied["applied"][0]["amount"]) * 100)
    assert round(float(statement["outstanding"]) * 100) == total - paid_cents


def test_settling_more_than_a_customer_owes_is_refused(invoke: Invoke) -> None:
    """A payment bigger than the debt is a question for the customer, not a row."""
    price_a_period(invoke)
    invoke(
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
    )
    result = invoke("invoice", "settle", "--customer", "CUS-1", "--amount", "9999.00")
    assert result.exit_code == 1
    assert "more than this customer owes" in result.stderr
    assert "is open" in result.stderr


def test_settling_for_a_customer_who_owes_nothing_is_refused(invoke: Invoke) -> None:
    invoke("init")
    invoke("partner", "add", "--code", "CUS-1", "--name", "Cafe Nile", "--role", "customer")
    result = invoke("invoice", "settle", "--customer", "CUS-1", "--amount", "10.00")
    assert result.exit_code == 1
    assert "owes nothing" in result.stderr


def test_settling_nothing_is_refused(invoke: Invoke) -> None:
    price_a_period(invoke)
    invoke(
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
    )
    result = invoke("invoice", "settle", "--customer", "CUS-1", "--amount", "0")
    assert result.exit_code == 1
    assert "more than nothing" in result.stderr


def test_a_disputed_invoice_keeps_its_balance_and_says_why(invoke: Invoke) -> None:
    """A dispute is not a credit: the money is still owed, the chasing is what changes."""
    price_a_period(invoke)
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
    disputed = json.loads(
        invoke("--json", "invoice", "dispute", "INV-1", "--reason", "rate is wrong").stdout
    )
    assert disputed["dispute_reason"] == "rate is wrong"
    assert disputed["disputed_at"]
    shown = json.loads(invoke("--json", "invoice", "show", "INV-1").stdout)
    assert shown["outstanding"] == issued["total"]
    assert "disputed since" in invoke("invoice", "show", "INV-1").stdout
    assert "rate is wrong" in invoke("invoice", "show", "INV-1").stdout


def test_a_dispute_can_be_resolved_and_then_raised_again(invoke: Invoke) -> None:
    price_a_period(invoke)
    invoke(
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
    )
    invoke("invoice", "dispute", "INV-1", "--reason", "rate is wrong")
    resolved = json.loads(invoke("--json", "invoice", "resolve", "INV-1").stdout)
    assert resolved["disputed_at"] is None
    again = invoke("invoice", "resolve", "INV-1")
    assert again.exit_code == 1
    assert "not disputed" in again.stderr
    assert invoke("invoice", "dispute", "INV-1", "--reason", "still wrong").exit_code == 0


def test_a_dispute_needs_a_reason_and_a_live_invoice(invoke: Invoke) -> None:
    price_a_period(invoke)
    invoke(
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
    )
    blank = invoke("invoice", "dispute", "INV-1", "--reason", "  ")
    assert blank.exit_code == 1
    assert "needs a reason" in blank.stderr
    invoke("invoice", "void", "INV-1", "--reason", "billed twice")
    voided = invoke("invoice", "dispute", "INV-1", "--reason", "rate is wrong")
    assert voided.exit_code == 1
    assert "nothing to dispute" in voided.stderr


def test_a_reminder_is_recorded_with_its_note_and_listed(invoke: Invoke) -> None:
    """Chasing a debt is a series of events, and the next person needs to see them."""
    price_a_period(invoke)
    invoke(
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
    )
    recorded = json.loads(
        invoke("--json", "invoice", "remind", "INV-1", "--note", "letter sent").stdout
    )
    assert recorded["invoice"] == "INV-1"
    assert recorded["note"] == "letter sent"
    listed = json.loads(invoke("--json", "invoice", "reminders", "INV-1").stdout)
    assert [entry["note"] for entry in listed["reminders"]] == ["letter sent"]
    assert "letter sent" in invoke("invoice", "reminders").stdout


def test_a_reminder_needs_something_to_ask_for(invoke: Invoke) -> None:
    """A reminder on a paid bill would make the chase look busier than it is."""
    price_a_period(invoke)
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
    total = round(float(issued["total"]) * 100)
    invoke("invoice", "pay", "INV-1", "--amount", f"{total / 100:.2f}")
    paid = invoke("invoice", "remind", "INV-1")
    assert paid.exit_code == 1
    assert "owes nothing" in paid.stderr


def test_a_reminder_about_a_void_bill_is_refused(invoke: Invoke) -> None:
    """There is nothing to ask for on a bill that was issued in error."""
    price_a_period(invoke)
    invoke(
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
    )
    invoke("invoice", "void", "INV-1", "--reason", "billed twice")
    result = invoke("invoice", "remind", "INV-1")
    assert result.exit_code == 1
    assert "nothing to ask for" in result.stderr


def test_no_reminders_says_so(invoke: Invoke) -> None:
    invoke("init")
    assert "no reminders" in invoke("invoice", "reminders").stdout


def test_terms_on_the_customer_set_the_day_the_bill_falls_due(invoke: Invoke) -> None:
    """Thirty-day terms mean the bill is not late the day after it was issued."""
    price_a_period(invoke)
    invoke("partner", "terms", "CUS-1", "--days", "30")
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
    today = datetime.now(tz=timezone.utc).date()
    assert issued["due_on"] == (today + timedelta(days=30)).isoformat()
    soon = (today + timedelta(days=10)).isoformat()
    assert json.loads(invoke("--json", "report", "overdue", "--as-of", soon).stdout)["count"] == 0
    late = (today + timedelta(days=40)).isoformat()
    report = json.loads(invoke("--json", "report", "overdue", "--as-of", late).stdout)
    assert report["count"] == 1
    assert report["invoices"][0]["number"] == "INV-1"
    assert report["invoices"][0]["days_overdue"] == 10
    assert report["open"] == issued["total"]


def test_a_customer_with_no_terms_has_no_due_date_and_is_never_late(invoke: Invoke) -> None:
    """A due date nobody agreed to is a claim, not a fact."""
    price_a_period(invoke)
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
    assert issued["due_on"] is None
    later = (datetime.now(tz=timezone.utc).date() + timedelta(days=90)).isoformat()
    assert json.loads(invoke("--json", "report", "overdue", "--as-of", later).stdout)["count"] == 0
    assert "nothing is past its due date" in invoke("report", "overdue").stdout


def test_a_disputed_overdue_bill_is_marked_and_negative_terms_are_refused(invoke: Invoke) -> None:
    price_a_period(invoke)
    invoke("partner", "terms", "CUS-1", "--days", "0")
    invoke(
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
    )
    invoke("invoice", "dispute", "INV-1", "--reason", "rate is wrong")
    later = (datetime.now(tz=timezone.utc).date() + timedelta(days=3)).isoformat()
    report = json.loads(invoke("--json", "report", "overdue", "--as-of", later).stdout)
    assert report["invoices"][0]["disputed"] is True
    assert "yes" in invoke("report", "overdue", "--as-of", later).stdout
    refused = invoke("partner", "terms", "CUS-1", "--days", "-5")
    assert refused.exit_code == 1
    assert "cannot be negative" in refused.stderr


def test_settling_shows_the_split_before_it_writes_anything(invoke: Invoke) -> None:
    """A mistake should cost a second look, not a correction in the books."""
    price_a_period(invoke)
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
    plan = json.loads(
        invoke(
            "--json",
            "invoice",
            "settle",
            "--customer",
            "CUS-1",
            "--amount",
            "1.00",
            "--dry-run",
        ).stdout
    )
    assert plan["planned"][0]["invoice"] == "INV-1"
    assert plan["planned"][0]["amount"] == "1.00"
    assert json.loads(invoke("--json", "invoice", "payments").stdout)["count"] == 0
    shown = json.loads(invoke("--json", "invoice", "show", "INV-1").stdout)
    assert shown["outstanding"] == issued["total"]


def test_a_disputed_bill_is_not_settled_by_a_transfer(invoke: Invoke) -> None:
    """The customer says it is wrong, so paying it would settle an argument nobody had."""
    price_a_period(invoke)
    invoke(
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
    )
    invoke("invoice", "dispute", "INV-1", "--reason", "rate is wrong")
    refused = invoke("invoice", "settle", "--customer", "CUS-1", "--amount", "1.00")
    assert refused.exit_code == 1
    assert "is disputed (INV-1)" in refused.stdout


def test_a_settlement_says_which_bills_it_left_alone(invoke: Invoke) -> None:
    price_a_period(invoke)
    invoke(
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
    )
    invoke("invoice", "dispute", "INV-1", "--reason", "the rate is wrong")
    printed = invoke("invoice", "settle", "--customer", "CUS-1", "--amount", "1.00")
    assert printed.exit_code == 1
    assert "every open bill for CUS-1 is disputed (INV-1)" in printed.stdout
