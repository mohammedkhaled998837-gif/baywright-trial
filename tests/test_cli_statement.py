"""The customer statement: one account, every bill and every movement, one balance."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from tests.conftest import Invoke
from tests.test_cli_invoice import TOMORROW, YESTERDAY, price_a_period


def issue(invoke: Invoke, number: str, customer: str = "CUS-1") -> dict[str, object]:
    """Issue one invoice for the priced period."""
    issued = json.loads(
        invoke(
            "--json",
            "invoice",
            "issue",
            "--number",
            number,
            "--customer",
            customer,
            "--from",
            YESTERDAY,
            "--to",
            TOMORROW,
        ).stdout
    )
    assert isinstance(issued, dict)
    return issued


def test_the_statement_covers_the_whole_account_in_one_running_balance(invoke: Invoke) -> None:
    """Two bills and a payment: the balance is the customer's, not one invoice's."""
    price_a_period(invoke)
    first = issue(invoke, "INV-1")
    invoke("invoice", "pay", "INV-1", "--amount", "2.00", "--reference", "BANK-1")
    invoke("invoice", "credit", "INV-1", "--amount", "1.00", "--reason", "late delivery")
    statement = json.loads(invoke("--json", "statement", "CUS-1").stdout)
    assert statement["customer"] == "CUS-1"
    assert statement["invoiced"] == first["total"]
    kinds = [entry["kind"] for entry in statement["entries"]]
    assert kinds == ["invoice INV-1", "payment INV-1", "credit INV-1"]
    balances = [entry["balance_after"] for entry in statement["entries"]]
    assert balances[0] == first["total"]
    assert statement["outstanding"] == balances[-1]
    assert statement["entries"][1]["detail"] == "BANK-1"
    assert statement["count"] == 3


def test_the_statement_leaves_out_a_void_invoice(invoke: Invoke) -> None:
    """A bill issued in error was never owed, so it is not on the account."""
    price_a_period(invoke)
    issue(invoke, "INV-1")
    invoke("invoice", "void", "INV-1", "--reason", "billed twice")
    statement = json.loads(invoke("--json", "statement", "CUS-1").stdout)
    assert statement["count"] == 0
    assert "nothing on the account" in invoke("statement", "CUS-1").stdout


def test_the_statement_is_about_one_customer_only(invoke: Invoke) -> None:
    """Another customer's bill must not appear on this account, whatever it owes."""
    price_a_period(invoke)
    invoke("partner", "add", "--code", "CUS-2", "--name", "Other Cafe", "--role", "customer")
    issue(invoke, "INV-1")
    invoke("invoice", "credit", "INV-1", "--amount", "1.00", "--reason", "late delivery")
    assert json.loads(invoke("--json", "statement", "CUS-2").stdout)["count"] == 0
    assert json.loads(invoke("--json", "statement", "CUS-1").stdout)["count"] == 2


def test_a_statement_for_a_partner_that_does_not_exist_is_refused(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("statement", "NOPE-1")
    assert result.exit_code == 1
    assert "no partner has that code" in result.stderr


def test_the_statement_text_names_the_totals(invoke: Invoke) -> None:
    price_a_period(invoke)
    issued = issue(invoke, "INV-1")
    text = invoke("statement", "CUS-1").stdout
    assert "INV-1" in text
    assert f"{issued['total']} invoiced" in text
    assert "still open" in text


def test_a_windowed_statement_carries_the_balance_forward(invoke: Invoke) -> None:
    """A statement that restarted from zero would tell a customer they owe less."""
    price_a_period(invoke)
    issued = issue(invoke, "INV-1")
    invoke("invoice", "pay", "INV-1", "--amount", "2.00")
    later = (datetime.now(tz=timezone.utc).date() + timedelta(days=1)).isoformat()
    windowed = json.loads(invoke("--json", "statement", "CUS-1", "--from", later).stdout)
    assert windowed["count"] == 0
    assert isinstance(issued["total"], str)
    expected = round(float(issued["total"]) * 100) - 200
    assert round(float(windowed["opening"]) * 100) == expected
    full = json.loads(invoke("--json", "statement", "CUS-1").stdout)
    assert windowed["opening"] != "0.00"
    assert windowed["outstanding"] == full["outstanding"]
    assert "brought forward" in invoke("statement", "CUS-1", "--from", later).stdout


def test_a_windowed_statement_shows_only_what_is_inside_it(invoke: Invoke) -> None:
    """The window hides lines; the balance after each line is still the real one."""
    price_a_period(invoke)
    issued = issue(invoke, "INV-1")
    invoke("invoice", "pay", "INV-1", "--amount", "1.00")
    statement = json.loads(invoke("--json", "statement", "CUS-1").stdout)
    first = statement["entries"][0]
    assert first["balance_after"] == issued["total"]
    today = datetime.now(tz=timezone.utc).date().isoformat()
    inside = json.loads(invoke("--json", "statement", "CUS-1", "--from", today).stdout)
    assert inside["count"] >= 1
