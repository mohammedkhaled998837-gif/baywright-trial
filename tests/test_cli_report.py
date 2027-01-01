"""The fill-rate report: what was ordered against what actually left."""

from __future__ import annotations

import json
from datetime import timedelta
from pathlib import Path

from baywright.clock import FixedClock
from tests.conftest import Invoke, seed_open_order
from tests.desk_day import DESK, TODAY
from tests.test_cli_invoice import price_a_period

YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def ship_a_full_order(invoke: Invoke) -> None:
    """One order, picked, packed and shipped in full."""
    seed_open_order(invoke)
    invoke("pick", "SO-1")
    invoke("pack", "SO-1")
    invoke("ship", "SO-1")


def test_a_full_shipment_is_a_hundred_percent(invoke: Invoke) -> None:
    ship_a_full_order(invoke)
    report = json.loads(
        invoke("--json", "report", "fill-rate", "--from", YESTERDAY, "--to", TOMORROW).stdout
    )
    assert report["count"] == 1
    assert report["orders"][0]["number"] == "SO-1"
    assert report["orders"][0]["ordered"] == "4"
    assert report["orders"][0]["shipped"] == "4"
    assert report["fill"] == 1.0


def test_a_short_shipment_lowers_the_fill_rate(invoke: Invoke) -> None:
    seed_open_order(invoke, ordered="12", stocked="5")
    invoke("pick", "SO-1", "--short")
    invoke("pack", "SO-1")
    invoke("ship", "SO-1", "--short")
    report = json.loads(
        invoke("--json", "report", "fill-rate", "--from", YESTERDAY, "--to", TOMORROW).stdout
    )
    assert report["orders"][0]["ordered"] == "12"
    assert report["orders"][0]["shipped"] == "5"
    assert report["fill"] == round(5 / 12, 4)


def test_the_report_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    ship_a_full_order(invoke)
    result = invoke("report", "fill-rate", "--from", YESTERDAY, "--to", TOMORROW)
    assert result.exit_code == 0
    assert "1 orders, 4 of 4 units shipped (100.0%)" in result.stdout
    assert "ORDER" in result.stdout


def test_a_period_with_nothing_shipped_says_so(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("report", "fill-rate", "--from", YESTERDAY, "--to", TOMORROW)
    assert result.exit_code == 0
    assert result.stdout.strip() == "no orders shipped in this period"


def test_the_throughput_report_counts_the_work_not_the_stock(invoke: Invoke) -> None:
    """A level is a photograph; the report is the moves, day by day."""
    seed_open_order(invoke)
    invoke("billing", "rate", "set", "--kind", "pick", "--rate", "1.00", "--from", YESTERDAY)
    invoke("billing", "run", "--from", YESTERDAY, "--to", TOMORROW)
    invoke("pick", "SO-1")
    invoke("pack", "SO-1")
    invoke("ship", "SO-1")
    report = json.loads(
        invoke("--json", "report", "throughput", "--from", YESTERDAY, "--to", TOMORROW).stdout
    )
    assert report["count"] >= 1
    total_moves = sum(day["moves"] for day in report["days"])
    assert total_moves >= 3
    shipped = sum(float(day["shipped"]) for day in report["days"])
    assert shipped == 4.0


def test_the_throughput_report_has_no_rows_for_a_quiet_period(invoke: Invoke) -> None:
    """A day nobody worked is absent, not a zero pretending to be a day."""
    invoke("init")
    report = json.loads(
        invoke(
            "--json", "report", "throughput", "--from", "2020-01-01", "--to", "2020-01-08"
        ).stdout
    )
    assert report["count"] == 0
    assert (
        "no stock moved in this period"
        in invoke("report", "throughput", "--from", "2020-01-01", "--to", "2020-01-08").stdout
    )


def test_a_late_order_is_named_with_how_much_of_it_is_still_here(
    invoke: Invoke, desk_clock: FixedClock
) -> None:
    """The promise was a day; the report says how far past it and what is left inside."""
    desk_clock.set(desk_clock.now().replace(year=2020, month=1, day=1))
    invoke("init")
    invoke("item", "add", "--sku", "MILK-1", "--name", "Milk 1L", "--shelf-life-days", "10")
    invoke("partner", "add", "--code", "CUS-1", "--name", "Cafe Nile", "--role", "customer")
    invoke("location", "add", "--code", "A-01-01", "--aisle", "1", "--bay", "1", "--level", "1")
    invoke(
        "order",
        "add",
        "--number",
        "SO-1",
        "--customer",
        "CUS-1",
        "--requested",
        "2020-01-01",
    )
    invoke("order", "add-line", "SO-1", "--item", "MILK-1", "--quantity", "5")
    report = json.loads(invoke("--json", "report", "late-orders", "--as-of", "2020-01-11").stdout)
    assert report["count"] == 1
    order = report["orders"][0]
    assert order["number"] == "SO-1"
    assert order["customer"] == "CUS-1"
    assert order["days_late"] == 10
    assert order["ordered"] == "5"
    assert order["short"] == "5"


def test_a_shipped_order_is_not_late_and_neither_is_one_wanted_today(invoke: Invoke) -> None:
    """Lateness is about what can still be acted on today, not about old dates."""
    invoke("init")
    invoke("item", "add", "--sku", "MILK-1", "--name", "Milk 1L", "--shelf-life-days", "10")
    invoke("partner", "add", "--code", "CUS-1", "--name", "Cafe Nile", "--role", "customer")
    invoke("order", "add", "--number", "SO-1", "--customer", "CUS-1", "--requested", "2020-01-01")
    assert (
        json.loads(invoke("--json", "report", "late-orders", "--as-of", "2020-01-01").stdout)[
            "count"
        ]
        == 0
    )
    assert "no order is late" in invoke("report", "late-orders", "--as-of", "2019-12-31").stdout


def test_the_balances_report_puts_the_customer_who_owes_most_first(invoke: Invoke) -> None:
    """One line per customer: what was billed, what came in, what is left."""
    seed_open_order(invoke)
    invoke("billing", "rate", "set", "--kind", "pick", "--rate", "1.00", "--from", YESTERDAY)
    invoke("handling", "rate", "set", "--kind", "receipt", "--rate", "0.10", "--from", YESTERDAY)
    invoke("handling", "rate", "set", "--kind", "shipment", "--rate", "0.50", "--from", YESTERDAY)
    invoke("billing", "run", "--from", YESTERDAY, "--to", TOMORROW)
    invoke("pick", "SO-1")
    invoke("pack", "SO-1")
    invoke("ship", "SO-1")
    invoke("handling", "run", "--from", YESTERDAY, "--to", TOMORROW)
    invoke("partner", "add", "--code", "CUS-2", "--name", "Other Cafe", "--role", "customer")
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
    invoke("invoice", "pay", "INV-1", "--amount", "1.00")
    report = json.loads(invoke("--json", "report", "balances").stdout)
    assert report["count"] == 1
    line = report["customers"][0]
    assert line["customer"] == "CUS-1"
    assert line["invoices"] == 1
    assert line["invoiced"] == issued["total"]
    assert line["paid"] == "1.00"
    assert round(float(line["open"]) * 100) == round(float(issued["total"]) * 100) - 100
    assert report["open"] == line["open"]


def test_a_void_invoice_is_not_a_customer_balance(invoke: Invoke) -> None:
    """A bill issued in error was never owed, so it is not on the customer's line."""
    seed_open_order(invoke)
    invoke("billing", "rate", "set", "--kind", "pick", "--rate", "1.00", "--from", YESTERDAY)
    invoke("handling", "rate", "set", "--kind", "receipt", "--rate", "0.10", "--from", YESTERDAY)
    invoke("handling", "rate", "set", "--kind", "shipment", "--rate", "0.50", "--from", YESTERDAY)
    invoke("billing", "run", "--from", YESTERDAY, "--to", TOMORROW)
    invoke("pick", "SO-1")
    invoke("pack", "SO-1")
    invoke("ship", "SO-1")
    invoke("handling", "run", "--from", YESTERDAY, "--to", TOMORROW)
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
    assert "no customer has been invoiced" in invoke("report", "balances").stdout


def test_the_shortage_report_names_the_orders_that_cannot_be_filled(invoke: Invoke) -> None:
    """Planned against one shelf in promise order, so the shortage is what is really left."""
    seed_open_order(invoke, ordered="6", stocked="4")
    invoke("order", "open", "SO-1")
    report = json.loads(invoke("--json", "report", "shortages").stdout)
    assert report["count"] == 1
    order = report["orders"][0]
    assert order["number"] == "SO-1"
    assert order["ordered"] == "6"
    assert order["shortage"] == "2"


def test_a_covered_order_is_not_a_shortage(invoke: Invoke) -> None:
    seed_open_order(invoke, ordered="4", stocked="10")
    invoke("order", "open", "SO-1")
    assert "every open order can be filled" in invoke("report", "shortages").stdout


def test_the_cash_report_dates_money_by_when_it_moved(invoke: Invoke) -> None:
    """A March bill paid in June is March revenue and June cash, and both are true."""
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
    invoke("invoice", "pay", "INV-1", "--amount", "2.00", "--paid-on", TODAY.isoformat())
    invoke(
        "invoice",
        "credit",
        "INV-1",
        "--amount",
        "1.00",
        "--reason",
        "late",
        "--credited-on",
        TODAY.isoformat(),
    )
    report = json.loads(invoke("--json", "report", "cash").stdout)
    month = report["months"][0]
    assert month["month"] == TODAY.isoformat()[:7]
    assert month["received"] == "2.00"
    assert month["credited"] == "1.00"
    assert month["written_off"] == "0.00"
    assert month["movements"] == 2
    assert report["received"] == "2.00"


def test_the_cash_report_says_when_no_money_has_moved(invoke: Invoke) -> None:
    invoke("init")
    assert "no money has moved" in invoke("report", "cash").stdout
    assert json.loads(invoke("--json", "report", "cash").stdout)["count"] == 0


def test_the_aging_bands_can_be_chosen_for_the_terms_the_business_uses(invoke: Invoke) -> None:
    """15-day terms are a different report from 30-day terms, and both are right."""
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
    later = (DESK.date() + timedelta(days=20)).isoformat()
    report = json.loads(
        invoke("--json", "report", "aging", "--as-of", later, "--buckets", "15,30,60").stdout
    )
    assert [band["bucket"] for band in report["buckets"]] == ["0-15", "16-30", "31-60", "61+"]
    counts = {band["bucket"]: band["count"] for band in report["buckets"]}
    assert counts == {"0-15": 0, "16-30": 1, "31-60": 0, "61+": 0}


def test_band_edges_that_do_not_rise_are_refused(invoke: Invoke) -> None:
    """A band that ends before it starts would swallow invoices without a trace."""
    invoke("init")
    for spec in ("30,15", "0", "-5", "abc", "30,30", "1,2,3,4,5,6,7"):
        result = invoke("report", "aging", "--buckets", spec)
        assert result.exit_code == 1, spec
        assert "band edge" in result.stderr or "more bands" in result.stderr


def test_the_dso_report_measures_only_invoices_paid_in_full(invoke: Invoke) -> None:
    """An invoice still open has no answer yet, and guessing one flatters the number."""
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
    empty = json.loads(invoke("--json", "report", "dso").stdout)
    assert empty["paid_in_full"] == 0
    assert "no invoice has been paid in full yet" in invoke("report", "dso").stdout
    total = round(float(issued["total"]) * 100)
    invoke(
        "invoice", "pay", "INV-1", "--amount", f"{total / 100:.2f}", "--paid-on", TODAY.isoformat()
    )
    report = json.loads(invoke("--json", "report", "dso").stdout)
    assert report["paid_in_full"] == 1
    assert report["average_days"] >= 0
    assert report["months"][0]["paid_in_full"] == 1


def test_an_invoice_closed_by_a_write_off_is_counted_apart(invoke: Invoke) -> None:
    """How a debt ended is not how long it took to pay, so it is not in the average."""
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
    invoke("invoice", "write-off", "INV-1", "--reason", "gone quiet")
    report = json.loads(invoke("--json", "report", "dso").stdout)
    assert report["written_off"] == 1
    assert report["paid_in_full"] == 0
    assert report["months"] == []


def test_an_invoice_closed_by_a_credit_is_counted_apart(invoke: Invoke) -> None:
    """A bill taken off in full was never paid, so it is not in the payment average."""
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
    invoke("invoice", "credit", "INV-1", "--amount", issued["total"], "--reason", "billed wrong")
    report = json.loads(invoke("--json", "report", "dso").stdout)
    assert report["credited"] == 1
    assert report["written_off"] == 0
    assert report["paid_in_full"] == 0


def test_a_void_invoice_is_not_measured_for_payment_speed(invoke: Invoke) -> None:
    """It was issued in error, so there was never a debt to be slow about."""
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
    report = json.loads(invoke("--json", "report", "dso").stdout)
    assert report["paid_in_full"] == 0
    assert report["credited"] == 0
    assert report["written_off"] == 0


def test_every_money_report_can_be_read_as_text(invoke: Invoke) -> None:
    """The text branch is what a person reads, so it is exercised with a real row in it."""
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
    invoke(
        "invoice",
        "pay",
        "INV-1",
        "--amount",
        f"{total / 2 / 100:.2f}",
        "--paid-on",
        TODAY.isoformat(),
    )
    for arguments in (
        ("report", "balances"),
        ("report", "cash"),
        ("report", "dso"),
        ("report", "aging"),
        ("report", "revenue"),
    ):
        result = invoke(*arguments)
        assert result.exit_code == 0, arguments
        assert result.stdout.strip(), arguments


def test_the_cash_report_can_be_narrowed_to_one_customer(invoke: Invoke) -> None:
    """A customer's cash is the same rows filtered by the bill they belong to."""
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
    invoke("invoice", "pay", "INV-1", "--amount", "3.00", "--paid-on", TODAY.isoformat())
    mine = json.loads(invoke("--json", "report", "cash", "--customer", "CUS-1").stdout)
    other = json.loads(invoke("--json", "report", "cash", "--customer", "CUS-2").stdout)
    everything = json.loads(invoke("--json", "report", "cash").stdout)
    assert mine["received"] == "3.00"
    assert other["count"] == 0
    assert everything["received"] == "3.00"
    assert mine["customer"] == "CUS-1"


def test_the_aging_report_can_be_read_one_customer_at_a_time(invoke: Invoke) -> None:
    """A total per band says how much is late; this says who is late."""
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
    report = json.loads(invoke("--json", "report", "aging", "--by-customer").stdout)
    assert report["count"] == 1
    line = report["customers"][0]
    assert line["customer"] == "CUS-1"
    assert set(line["buckets"]) == {"0-30", "31-60", "61-90", "90+"}
    assert line["buckets"]["0-30"] == line["open"]
    text = invoke("report", "aging", "--by-customer").stdout
    assert "CUSTOMER" in text
    assert "CUS-1" in text


def test_the_aging_report_says_so_when_no_customer_owes_anything(invoke: Invoke) -> None:
    invoke("init")
    assert "no customer owes anything" in invoke("report", "aging", "--by-customer").stdout


def test_a_customers_aging_line_matches_their_balance(invoke: Invoke) -> None:
    """Both read the same balance, so the two pages cannot disagree about one customer."""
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
    aging_line = json.loads(invoke("--json", "report", "aging", "--by-customer").stdout)[
        "customers"
    ][0]
    balance_line = json.loads(invoke("--json", "report", "balances").stdout)["customers"][0]
    assert aging_line["open"] == balance_line["open"]


def test_the_cash_report_can_be_read_per_customer(invoke: Invoke) -> None:
    """One answers when the money moved, the other whose money it was."""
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
    invoke("invoice", "pay", "INV-1", "--amount", "3.00")
    invoke("invoice", "credit", "INV-1", "--amount", "1.00", "--reason", "late")
    report = json.loads(invoke("--json", "report", "cash", "--by-customer").stdout)
    assert report["count"] == 1
    line = report["customers"][0]
    assert line["customer"] == "CUS-1"
    assert line["received"] == "3.00"
    assert line["credited"] == "1.00"
    assert line["movements"] == 2
    assert report["received"] == "3.00"
    text = invoke("report", "cash", "--by-customer").stdout
    assert "CUSTOMER" in text
    assert "CUS-1" in text


def test_the_cash_report_per_customer_says_so_when_nothing_moved(invoke: Invoke) -> None:
    invoke("init")
    assert "no money has moved" in invoke("report", "cash", "--by-customer").stdout


def test_the_payment_speed_report_can_measure_one_customer(invoke: Invoke) -> None:
    """Whether a customer pays in a week or a quarter decides their terms."""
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
    mine = json.loads(invoke("--json", "report", "dso", "--customer", "CUS-1").stdout)
    other = json.loads(invoke("--json", "report", "dso", "--customer", "CUS-2").stdout)
    assert mine["paid_in_full"] == 1
    assert mine["customer"] == "CUS-1"
    assert other["paid_in_full"] == 0
    assert other["months"] == []


def test_a_disputed_invoice_is_marked_on_the_customer_aging_line(invoke: Invoke) -> None:
    """A debt nobody may chase belongs in its own column, not inside the total alone."""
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
    before = json.loads(invoke("--json", "report", "aging", "--by-customer").stdout)["customers"][0]
    assert before["disputed"] == "0.00"
    invoke("invoice", "dispute", "INV-1", "--reason", "rate is wrong")
    after = json.loads(invoke("--json", "report", "aging", "--by-customer").stdout)["customers"][0]
    assert after["open"] == issued["total"]
    assert after["disputed"] == issued["total"]
    assert "DISPUTED" in invoke("report", "aging", "--by-customer").stdout


def test_the_unchased_report_names_the_bills_nobody_asked_about(invoke: Invoke) -> None:
    """A reminder sent is a fact; the fact that matters on a Monday is the opposite."""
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
    report = json.loads(invoke("--json", "report", "unchased").stdout)
    assert report["count"] == 1
    assert report["invoices"][0]["number"] == "INV-1"
    assert report["invoices"][0]["days_since_reminder"] is None
    invoke("invoice", "remind", "INV-1", "--note", "called")
    after = json.loads(invoke("--json", "report", "unchased").stdout)
    assert after["count"] == 0
    assert "every open bill has been asked about" in invoke("report", "unchased").stdout


def test_a_disputed_bill_is_not_something_to_chase(invoke: Invoke) -> None:
    """The customer is on the phone, so a reminder is the wrong move and the report knows."""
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
    assert json.loads(invoke("--json", "report", "unchased").stdout)["count"] == 0


def test_a_reminder_outside_the_window_leaves_the_bill_unchased(invoke: Invoke) -> None:
    """The window is the operator's: a reminder from a month ago is not a reminder."""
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
    invoke("invoice", "remind", "INV-1", "--note", "called")
    later = (DESK.date() + timedelta(days=30)).isoformat()
    report = json.loads(invoke("--json", "report", "unchased", "--as-of", later).stdout)
    assert report["count"] == 1
    assert report["invoices"][0]["days_since_reminder"] >= 29


def test_the_forecast_puts_each_bill_in_the_week_it_falls_due(invoke: Invoke) -> None:
    """Treasury asks what is due in the next weeks, not what is owed in total."""
    price_a_period(invoke)
    invoke("partner", "terms", "CUS-1", "--days", "10")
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
    report = json.loads(invoke("--json", "report", "forecast").stdout)
    weeks = report["weeks"]
    assert len(weeks) == 4
    second = weeks[1]
    assert second["invoices"] == 1
    assert second["due"] == issued["total"]
    assert weeks[0]["invoices"] == 0


def test_a_past_due_bill_is_collected_into_one_row_at_the_front(invoke: Invoke) -> None:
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
    later = (DESK.date() + timedelta(days=5)).isoformat()
    report = json.loads(invoke("--json", "report", "forecast", "--as-of", later).stdout)
    assert report["weeks"][0]["label"] == "past due"
    assert report["weeks"][0]["invoices"] == 1
    assert "past due" in invoke("report", "forecast", "--as-of", later).stdout


def test_disputed_and_undated_bills_are_left_out_and_counted(invoke: Invoke) -> None:
    """A customer who says the bill is wrong is not going to pay it on the due date."""
    price_a_period(invoke)
    invoke("partner", "terms", "CUS-1", "--days", "5")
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
    report = json.loads(invoke("--json", "report", "forecast").stdout)
    assert report["disputed"] != "0.00"
    assert sum(week["invoices"] for week in report["weeks"]) == 0


def test_a_bill_due_beyond_the_horizon_is_not_in_the_forecast(invoke: Invoke) -> None:
    """Sixty-day terms are not this month's money, and pretending otherwise is a lie."""
    price_a_period(invoke)
    invoke("partner", "terms", "CUS-1", "--days", "60")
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
    report = json.loads(invoke("--json", "report", "forecast").stdout)
    assert sum(week["invoices"] for week in report["weeks"]) == 0


def test_a_forecast_of_no_weeks_and_a_void_bill_are_handled(invoke: Invoke) -> None:
    """Zero weeks is a mistake, and a void bill was never going to be paid."""
    price_a_period(invoke)
    invoke("partner", "terms", "CUS-1", "--days", "3")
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
    report = json.loads(invoke("--json", "report", "forecast").stdout)
    assert sum(week["invoices"] for week in report["weeks"]) == 0
    refused = invoke("report", "forecast", "--weeks", "0")
    assert refused.exit_code == 1
    assert "at least one week" in refused.stderr


def test_a_bill_not_yet_due_is_not_overdue(invoke: Invoke) -> None:
    """Terms of thirty days mean today is not late, whatever the calendar says."""
    price_a_period(invoke)
    invoke("partner", "terms", "CUS-1", "--days", "30")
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
    soon = (DESK.date() + timedelta(days=5)).isoformat()
    assert json.loads(invoke("--json", "report", "overdue", "--as-of", soon).stdout)["count"] == 0


def test_the_payment_speed_report_says_so_before_anything_is_paid(invoke: Invoke) -> None:
    """An empty report is a sentence, not a table with no rows in it."""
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
    assert "no invoice has been paid in full yet" in invoke("report", "dso").stdout


def test_a_paid_bill_is_not_in_the_forecast(invoke: Invoke) -> None:
    """Money that already arrived is not money expected."""
    price_a_period(invoke)
    invoke("partner", "terms", "CUS-1", "--days", "3")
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
    report = json.loads(invoke("--json", "report", "forecast").stdout)
    assert sum(week["invoices"] for week in report["weeks"]) == 0


def test_a_negative_window_and_a_paid_bill_are_not_chased(invoke: Invoke) -> None:
    """A negative window is a mistake, and a paid bill has nothing to ask about."""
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
    assert json.loads(invoke("--json", "report", "unchased").stdout)["count"] == 0
    refused = invoke("report", "unchased", "--within-days", "-1")
    assert refused.exit_code == 1
    assert "cannot be negative" in refused.stderr


def test_the_fill_rate_can_be_read_one_line_per_customer(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("allocate", "SO-1")
    invoke("pick", "SO-1", "--short")
    invoke("pack", "SO-1")
    invoke("ship", "SO-1", "--short")
    found = json.loads(
        invoke(
            "--json", "report", "fill-rate", "--from", YESTERDAY, "--to", TOMORROW, "--by-customer"
        ).stdout
    )
    assert found["count"] == 1
    entry = found["customers"][0]
    assert entry["customer"] == "CUS-1"
    assert entry["orders"] == 1
    assert entry["ordered"] == "4"
    assert entry["shipped"] == "4"
    assert entry["fill"] == 1.0


def test_the_customer_fill_rate_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    invoke("allocate", "SO-1")
    invoke("pick", "SO-1")
    invoke("pack", "SO-1")
    invoke("ship", "SO-1")
    target = tmp_path / "fill.csv"
    printed = invoke(
        "report",
        "fill-rate",
        "--from",
        YESTERDAY,
        "--to",
        TOMORROW,
        "--by-customer",
        "--csv",
        str(target),
    )
    assert printed.exit_code == 0
    assert "wrote 1 rows of customers" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "CUSTOMER,ORDERS,ORDERED,SHIPPED,FILL"
    assert lines[1] == "CUS-1,1,4,4,100.0%"
