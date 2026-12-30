"""The cash reports as files: months, days to pay, and the weeks ahead."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke, seed_open_order

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def a_paid_invoice(invoke: Invoke) -> str:
    """Issue INV-1, pay it in full, and hand back its total."""
    seed_open_order(invoke)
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
    total = str(issued["total"])
    invoke("invoice", "pay", "INV-1", "--amount", total)
    return total


def test_the_months_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_paid_invoice(invoke)
    target = tmp_path / "cash.csv"
    printed = invoke("report", "cash", "--csv", str(target))
    assert printed.exit_code == 0
    assert "rows of months" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "MONTH,RECEIVED,CREDITED,WRITTEN OFF,MOVEMENTS"
    assert len(lines) == 2


def test_the_days_to_pay_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_paid_invoice(invoke)
    target = tmp_path / "dso.csv"
    printed = invoke("report", "dso", "--csv", str(target))
    assert printed.exit_code == 0
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "MONTH,PAID IN FULL,AVERAGE DAYS,WORST"
    assert lines[1].startswith(f"{TODAY.year:04d}-{TODAY.month:02d},1,")


def test_the_forecast_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_paid_invoice(invoke)
    target = tmp_path / "forecast.csv"
    printed = invoke("report", "forecast", "--csv", str(target))
    assert printed.exit_code == 0
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "WEEK,STARTS ON,INVOICES,DUE"
    assert len(lines) >= 2


def test_the_money_per_customer_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_paid_invoice(invoke)
    target = tmp_path / "cash-customers.csv"
    printed = invoke("report", "cash", "--by-customer", "--csv", str(target))
    assert printed.exit_code == 0
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "CUSTOMER,RECEIVED,CREDITED,WRITTEN OFF,MOVEMENTS"
    assert lines[1].startswith("CUS-1,")


def test_the_days_to_pay_can_be_read_per_customer(invoke: Invoke, tmp_path: Path) -> None:
    a_paid_invoice(invoke)
    found = json.loads(invoke("--json", "report", "dso", "--by-customer").stdout)
    assert found["count"] == 1
    assert found["customers"][0]["customer"] == "CUS-1"
    assert found["customers"][0]["paid_in_full"] == 1
    target = tmp_path / "dso-customers.csv"
    printed = invoke("report", "dso", "--by-customer", "--csv", str(target))
    assert "wrote 1 rows of customers" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "CUSTOMER,PAID IN FULL,AVERAGE DAYS,WORST"
    assert lines[1].startswith("CUS-1,1,")


def test_no_paid_bill_means_no_days_to_average(invoke: Invoke) -> None:
    seed_open_order(invoke)
    printed = invoke("report", "dso", "--by-customer")
    assert printed.exit_code == 0
    assert "nothing to average" in printed.stdout


def test_the_forecast_can_be_read_per_customer(invoke: Invoke, tmp_path: Path) -> None:
    an_open_invoice = a_paid_invoice  # noqa: F841 - the same world, one bill
    an_open_invoice(invoke)
    invoke("invoice", "pay", "INV-1", "--amount", "1.00")
    found = json.loads(invoke("--json", "report", "forecast", "--by-customer").stdout)
    assert found["count"] == 0
    assert "nothing falls due" in invoke("report", "forecast", "--by-customer").stdout


def test_a_bill_with_a_due_date_shows_in_the_customer_forecast(
    invoke: Invoke, tmp_path: Path
) -> None:
    seed_open_order(invoke)
    invoke("partner", "terms", "CUS-1", "--days", "7")
    invoke("billing", "rate", "set", "--kind", "pick", "--rate", "1.00", "--from", YESTERDAY)
    invoke("billing", "run", "--from", YESTERDAY, "--to", TOMORROW)
    invoke("pick", "SO-1")
    invoke("pack", "SO-1")
    invoke("ship", "SO-1")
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
    found = json.loads(invoke("--json", "report", "forecast", "--by-customer").stdout)
    assert found["customers"][0]["customer"] == "CUS-1"
    assert found["customers"][0]["due"] == issued["total"]
    target = tmp_path / "forecast-customers.csv"
    invoke("report", "forecast", "--by-customer", "--csv", str(target))
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "CUSTOMER,INVOICES,DUE"
    assert lines[1].startswith("CUS-1,1,")


def test_a_void_or_unpaid_bill_does_not_enter_the_customer_days(invoke: Invoke) -> None:
    a_paid_invoice(invoke)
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
    invoke(
        "invoice",
        "issue",
        "--number",
        "INV-3",
        "--customer",
        "CUS-1",
        "--from",
        YESTERDAY,
        "--to",
        TOMORROW,
    )
    invoke("invoice", "void", "INV-3", "--reason", "issued twice")
    found = json.loads(invoke("--json", "report", "dso", "--by-customer").stdout)
    assert found["customers"][0]["paid_in_full"] == 1


def test_a_disputed_bill_is_left_out_of_the_customer_forecast(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "terms", "CUS-1", "--days", "7")
    invoke("billing", "rate", "set", "--kind", "pick", "--rate", "1.00", "--from", YESTERDAY)
    invoke("billing", "run", "--from", YESTERDAY, "--to", TOMORROW)
    invoke("pick", "SO-1")
    invoke("pack", "SO-1")
    invoke("ship", "SO-1")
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
    found = json.loads(invoke("--json", "report", "forecast", "--by-customer").stdout)
    assert found["count"] == 0


def test_the_customer_days_are_printed_with_their_columns(invoke: Invoke) -> None:
    a_paid_invoice(invoke)
    printed = invoke("report", "dso", "--by-customer")
    assert printed.exit_code == 0
    assert "PAID IN FULL" in printed.stdout
    assert "CUS-1" in printed.stdout


def test_the_customer_forecast_is_printed_with_its_columns(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "terms", "CUS-1", "--days", "7")
    invoke("billing", "rate", "set", "--kind", "pick", "--rate", "1.00", "--from", YESTERDAY)
    invoke("billing", "run", "--from", YESTERDAY, "--to", TOMORROW)
    invoke("pick", "SO-1")
    invoke("pack", "SO-1")
    invoke("ship", "SO-1")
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
    printed = invoke("report", "forecast", "--by-customer")
    assert printed.exit_code == 0
    assert "CUS-1" in printed.stdout
    assert "DUE" in printed.stdout
