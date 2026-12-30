"""The receivables page: the numbers a Monday needs, each agreeing with its own report."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke, seed_open_order

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()
TERMS = 7
LATER = (TODAY + timedelta(days=TERMS * 2)).isoformat()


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


def test_an_empty_book_reads_as_zero(invoke: Invoke) -> None:
    seed_open_order(invoke)
    page = json.loads(invoke("--json", "report", "ar").stdout)
    assert page["open_invoices"] == 0
    assert page["open_money"] == "0.00"
    assert page["fees"] == []


def test_the_page_agrees_with_the_reports_it_summarises(invoke: Invoke) -> None:
    total = an_invoice(invoke, terms=TERMS)
    page = json.loads(invoke("--json", "report", "ar", "--as-of", LATER).stdout)
    aging = json.loads(invoke("--json", "report", "overdue", "--as-of", LATER).stdout)
    assert page["open_invoices"] == 1
    assert page["open_money"] == total
    assert page["overdue_invoices"] == len(aging["invoices"])
    assert page["overdue_money"] == aging["invoices"][0]["open"]


def test_a_disputed_bill_is_open_and_counted_apart(invoke: Invoke) -> None:
    an_invoice(invoke)
    invoke("invoice", "dispute", "INV-1", "--reason", "the rate is wrong")
    page = json.loads(invoke("--json", "report", "ar").stdout)
    assert page["open_invoices"] == 1
    assert page["disputed_invoices"] == 1
    assert page["disputed_money"] == page["open_money"]


def test_a_standing_promise_is_counted_once_per_bill(invoke: Invoke) -> None:
    an_invoice(invoke)
    invoke("invoice", "plan", "INV-1", "--parts", "2", "--first-on", TOMORROW, "--record")
    page = json.loads(invoke("--json", "report", "ar").stdout)
    assert page["promised_invoices"] == 1
    assert page["broken_promises"] == 0


def test_a_broken_promise_is_reported_with_what_is_still_owed(invoke: Invoke) -> None:
    total = an_invoice(invoke)
    invoke("invoice", "promise", "INV-1", "--on", TOMORROW)
    page = json.loads(invoke("--json", "report", "ar", "--as-of", LATER).stdout)
    assert page["broken_promises"] == 1
    assert page["broken_money"] == total


def test_the_fees_are_added_up_by_month(invoke: Invoke) -> None:
    an_invoice(invoke)
    invoke("invoice", "fee", "INV-1", "--amount", "12.00", "--reason", "late fee")
    page = json.loads(invoke("--json", "report", "ar").stdout)
    assert page["fees"][0]["month"] == TODAY.isoformat()[:7]
    assert page["fees"][0]["amount"] == "12.00"


def test_the_page_is_printed_line_by_line(invoke: Invoke) -> None:
    an_invoice(invoke)
    printed = invoke("report", "ar")
    assert printed.exit_code == 0
    for label in ("open", "late", "unchased", "disputed", "promised", "broken"):
        assert label in printed.stdout


def test_the_book_can_be_read_one_customer_at_a_time(invoke: Invoke) -> None:
    total = an_invoice(invoke, terms=TERMS)
    page = json.loads(invoke("--json", "report", "ar", "--by-customer", "--as-of", LATER).stdout)
    assert len(page["customers"]) == 1
    book = page["customers"][0]
    assert book["customer"] == "CUS-1"
    assert book["name"] == "Cafe Nile"
    assert book["open"] == total
    assert book["overdue"] == total


def test_a_customer_book_counts_a_plan_once(invoke: Invoke) -> None:
    total = an_invoice(invoke)
    invoke("invoice", "plan", "INV-1", "--parts", "3", "--first-on", TOMORROW, "--record")
    page = json.loads(invoke("--json", "report", "ar", "--by-customer").stdout)
    assert page["customers"][0]["promised"] == total


def test_an_empty_book_says_so_one_customer_at_a_time(invoke: Invoke) -> None:
    seed_open_order(invoke)
    printed = invoke("report", "ar", "--by-customer")
    assert printed.exit_code == 0
    assert "no customer holds open money" in printed.stdout


def test_the_customer_book_is_printed_with_its_columns(invoke: Invoke) -> None:
    an_invoice(invoke)
    printed = invoke("report", "ar", "--by-customer")
    assert "CUSTOMER" in printed.stdout
    assert "PROMISED" in printed.stdout


def test_the_book_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    an_invoice(invoke)
    target = tmp_path / "book.csv"
    printed = invoke("report", "ar", "--csv", str(target))
    assert printed.exit_code == 0
    assert "wrote 9 rows of the book" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "MEASURE,BILLS,AMOUNT"
    assert lines[1].startswith("open,1,")


def test_the_customer_book_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    an_invoice(invoke)
    target = tmp_path / "customers.csv"
    printed = invoke("report", "ar", "--by-customer", "--csv", str(target))
    assert printed.exit_code == 0
    assert "wrote 1 rows of customers" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "CUSTOMER,NAME,OPEN,OVERDUE,PROMISED,BROKEN,EXPECTED"
    assert lines[1].startswith("CUS-1,Cafe Nile,")


def test_csv_can_be_written_to_stdout_for_a_pipe(invoke: Invoke) -> None:
    an_invoice(invoke)
    printed = invoke("report", "ar", "--by-customer", "--csv", "-")
    assert printed.exit_code == 0
    assert printed.stdout.startswith("CUSTOMER,NAME,OPEN,OVERDUE,PROMISED,BROKEN,EXPECTED")


def test_the_page_counts_the_kept_promises_and_the_bills_to_decide(invoke: Invoke) -> None:
    total = an_invoice(invoke)
    invoke("invoice", "promise", "INV-1", "--on", TOMORROW)
    invoke("invoice", "pay", "INV-1", "--amount", total)
    page = json.loads(invoke("--json", "report", "ar").stdout)
    assert page["kept_promises"] == 1
    assert page["write_off_candidates"] == 0
    assert page["write_off_money"] == "0.00"


def test_the_customer_book_is_printed_for_people(invoke: Invoke) -> None:
    an_invoice(invoke)
    printed = invoke("report", "ar", "--by-customer")
    assert printed.exit_code == 0
    assert "Cafe Nile" in printed.stdout


def test_the_page_says_what_is_expected_in_the_next_weeks(invoke: Invoke) -> None:
    an_invoice(invoke, terms=TERMS)
    page = json.loads(invoke("--json", "report", "ar", "--weeks", "2").stdout)
    assert page["expected_weeks"] == 2
    assert float(page["expected_money"]) > 0
    printed = invoke("report", "ar", "--weeks", "2")
    assert "due in the next 2 weeks" in printed.stdout


def test_one_customer_page_carries_their_own_numbers(invoke: Invoke) -> None:
    total = an_invoice(invoke, terms=TERMS)
    page = json.loads(
        invoke("--json", "report", "ar", "--customer", "CUS-1", "--as-of", LATER).stdout
    )
    assert page["customer"] == "CUS-1"
    assert page["open"] == total
    assert page["overdue"] == total
    printed = invoke("report", "ar", "--customer", "CUS-1", "--as-of", LATER)
    assert "Cafe Nile" in printed.stdout
    empty = invoke("report", "ar", "--customer", "CUS-9")
    assert "holds no open money" in empty.stdout


def test_the_customer_line_says_what_is_expected_from_them(invoke: Invoke) -> None:
    total = an_invoice(invoke, terms=TERMS)
    invoke("invoice", "promise", "INV-1", "--on", LATER)
    page = json.loads(invoke("--json", "report", "ar", "--by-customer").stdout)
    assert page["customers"][0]["promised"] == total
    assert page["customers"][0]["expected"] == total
    printed = invoke("report", "ar", "--by-customer")
    assert "EXPECTED" in printed.stdout


def test_the_book_can_be_exported_one_row_per_bill(invoke: Invoke) -> None:
    total = an_invoice(invoke, terms=TERMS)
    invoke("invoice", "promise", "INV-1", "--on", LATER)
    found = json.loads(invoke("--json", "report", "ar", "--invoices").stdout)
    assert found["count"] == 1
    assert found["outstanding"] == total
    bill = found["bills"][0]
    assert bill["invoice"] == "INV-1"
    assert bill["customer"] == "CUS-1"
    assert bill["name"] == "Cafe Nile"
    assert bill["total"] == total
    assert bill["paid"] == "0.00"
    assert bill["outstanding"] == total
    assert bill["due"] is not None
    assert bill["days_late"] == 0
    assert bill["disputed"] is False
    assert bill["promised_on"] == LATER


def test_a_paid_bill_leaves_the_export(invoke: Invoke) -> None:
    total = an_invoice(invoke)
    invoke("invoice", "pay", "INV-1", "--amount", total)
    found = json.loads(invoke("--json", "report", "ar", "--invoices").stdout)
    assert found["count"] == 0
    printed = invoke("report", "ar", "--invoices")
    assert "no bill is holding money" in printed.stdout


def test_a_disputed_bill_is_marked_in_the_export(invoke: Invoke) -> None:
    an_invoice(invoke)
    invoke("invoice", "dispute", "INV-1", "--reason", "the rate is wrong")
    found = json.loads(invoke("--json", "report", "ar", "--invoices").stdout)
    assert found["bills"][0]["disputed"] is True


def test_the_export_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    an_invoice(invoke)
    target = tmp_path / "ar.csv"
    printed = invoke("report", "ar", "--invoices", "--csv", str(target))
    assert printed.exit_code == 0
    assert "wrote 1 rows of open bills" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    headers = "INVOICE,CUSTOMER,NAME,CURRENCY,ISSUED,DUE,TOTAL,PAID,OUTSTANDING,DAYS LATE"
    assert lines[0] == headers + ",DISPUTED,PROMISED"
    assert lines[1].startswith("INV-1,CUS-1,Cafe Nile,")
