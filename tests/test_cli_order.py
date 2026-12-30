"""The order commands: taking the demand, opening it and listing it."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from tests.conftest import CliResult, Invoke, seed_open_order


def seed(invoke: Invoke) -> None:
    invoke("init")
    invoke("item", "add", "--sku", "BOLT-M8", "--name", "Hex bolt M8")
    invoke("partner", "add", "--code", "CUS-1", "--name", "Cafe Nile", "--role", "customer")


def add_order(invoke: Invoke, *extra: str, number: str = "SO-1001") -> CliResult:
    return invoke("order", "add", "--number", number, "--customer", "CUS-1", *extra)


def add_line(invoke: Invoke, *extra: str, number: str = "SO-1001") -> CliResult:
    return invoke("order", "add-line", number, "--item", "BOLT-M8", *extra)


def test_an_order_opens_as_a_draft(invoke: Invoke) -> None:
    seed(invoke)
    result = add_order(invoke)
    assert result.exit_code == 0
    assert result.stdout.strip() == "order SO-1001 opened for CUS-1 (draft)"


def test_the_requested_date_is_kept_as_the_end_of_that_day(invoke: Invoke) -> None:
    seed(invoke)
    add_order(invoke, "--requested", "2026-12-30")
    payload = json.loads(invoke("--json", "order", "show", "SO-1001").stdout)
    assert payload["order"]["requested_at"] == "2026-12-30T23:59:59+00:00"


def test_a_partner_that_is_not_a_customer_is_refused(invoke: Invoke) -> None:
    seed(invoke)
    invoke("partner", "add", "--code", "SUP-1", "--name", "Nile Dairy", "--role", "supplier")
    result = invoke("order", "add", "--number", "SO-9", "--customer", "SUP-1")
    assert result.exit_code == 1
    assert "not a customer" in result.stderr


def test_a_line_is_added_and_numbered(invoke: Invoke) -> None:
    seed(invoke)
    add_order(invoke)
    first = add_line(invoke, "--quantity", "12")
    second = add_line(invoke, "--quantity", "2.5")
    assert first.stdout.strip() == "line 1 added to SO-1001: 12 BOLT-M8"
    assert second.stdout.strip() == "line 2 added to SO-1001: 2.5 BOLT-M8"


def test_a_line_needs_a_known_item(invoke: Invoke) -> None:
    seed(invoke)
    add_order(invoke)
    result = invoke("order", "add-line", "SO-1001", "--item", "NOPE-1", "--quantity", "1")
    assert result.exit_code == 2
    assert "no item has this sku" in result.stderr


def test_opening_an_empty_order_is_refused(invoke: Invoke) -> None:
    seed(invoke)
    add_order(invoke)
    result = invoke("order", "open", "SO-1001")
    assert result.exit_code == 1
    assert "needs at least one line" in result.stderr


def test_an_opened_order_takes_no_more_lines(invoke: Invoke) -> None:
    seed(invoke)
    add_order(invoke)
    add_line(invoke, "--quantity", "1")
    invoke("order", "open", "SO-1001")
    result = add_line(invoke, "--quantity", "1")
    assert result.exit_code == 1
    assert "only a draft order takes new lines" in result.stderr


def test_show_prints_the_header_and_the_lines(invoke: Invoke) -> None:
    seed(invoke)
    add_order(invoke)
    add_line(invoke, "--quantity", "12")
    result = invoke("order", "show", "SO-1001")
    assert result.exit_code == 0
    lines = [line for line in result.stdout.splitlines() if line.strip()]
    assert lines[0].split() == ["NUMBER", "CUSTOMER", "STATUS", "REQUESTED"]
    assert lines[2].split() == ["SO-1001", "CUS-1", "draft"]
    assert lines[-1].split() == ["1", "BOLT-M8", "12"]


def test_show_says_so_when_an_order_has_no_lines(invoke: Invoke) -> None:
    seed(invoke)
    add_order(invoke)
    assert "no lines" in invoke("order", "show", "SO-1001").stdout


def test_show_reports_an_unknown_number(invoke: Invoke) -> None:
    seed(invoke)
    result = invoke("order", "show", "SO-404")
    assert result.exit_code == 2
    assert "no order has this number" in result.stderr


def test_the_list_can_be_narrowed_by_status(invoke: Invoke) -> None:
    seed(invoke)
    add_order(invoke, number="SO-1")
    add_order(invoke, number="SO-2")
    add_line(invoke, "--quantity", "1", number="SO-1")
    invoke("order", "open", "SO-1")
    opened = json.loads(invoke("--json", "order", "list", "--status", "open").stdout)
    assert [entry["number"] for entry in opened["orders"]] == ["SO-1"]
    drafts = json.loads(invoke("--json", "order", "list", "--status", "draft").stdout)
    assert [entry["number"] for entry in drafts["orders"]] == ["SO-2"]


def test_an_empty_listing_says_so(invoke: Invoke) -> None:
    seed(invoke)
    result = invoke("order", "list")
    assert result.exit_code == 0
    assert "no orders" in result.stdout


def an_unpaid_bill(invoke: Invoke) -> None:
    """Leave CUS-1 holding one issued, unpaid invoice - the money that triggers a hold."""
    today = datetime.now(tz=timezone.utc).date()
    first = (today - timedelta(days=1)).isoformat()
    last = (today + timedelta(days=1)).isoformat()
    seed_open_order(invoke)
    invoke("billing", "rate", "set", "--kind", "pick", "--rate", "1.00", "--from", first)
    invoke("handling", "rate", "set", "--kind", "receipt", "--rate", "0.10", "--from", first)
    invoke("handling", "rate", "set", "--kind", "shipment", "--rate", "0.50", "--from", first)
    invoke("billing", "run", "--from", first, "--to", last)
    invoke("pick", "SO-1")
    invoke("pack", "SO-1")
    invoke("ship", "SO-1")
    invoke("handling", "run", "--from", first, "--to", last)
    invoke(
        "invoice",
        "issue",
        "--number",
        "INV-1",
        "--customer",
        "CUS-1",
        "--from",
        first,
        "--to",
        last,
    )


def test_a_customer_over_their_limit_cannot_open_an_order(invoke: Invoke) -> None:
    an_unpaid_bill(invoke)
    invoke("partner", "credit-limit", "CUS-1", "--amount", "0.01")
    refused = add_order(invoke, number="SO-2002")
    assert refused.exit_code == 1
    assert "CUS-1 is over their credit limit" in refused.stderr
    assert "--allow-over-limit" in refused.stderr


def test_the_risk_can_be_taken_on_purpose(invoke: Invoke) -> None:
    an_unpaid_bill(invoke)
    invoke("partner", "credit-limit", "CUS-1", "--amount", "0.01")
    taken = add_order(invoke, "--allow-over-limit", number="SO-2003")
    assert taken.exit_code == 0
    assert "SO-2003 opened for CUS-1" in taken.stdout


def test_a_customer_inside_their_limit_orders_as_usual(invoke: Invoke) -> None:
    an_unpaid_bill(invoke)
    invoke("partner", "credit-limit", "CUS-1", "--amount", "100000.00")
    allowed = add_order(invoke, number="SO-2004")
    assert allowed.exit_code == 0


def test_a_customer_on_hold_cannot_open_an_order(invoke: Invoke) -> None:
    seed(invoke)
    invoke("partner", "hold", "CUS-1", "--reason", "cheque bounced on the 12th")
    refused = add_order(invoke, number="SO-2005")
    assert refused.exit_code == 1
    assert "CUS-1 is on credit hold" in refused.stderr
    assert "cheque bounced on the 12th" in refused.stderr
    assert "partner release" in refused.stderr


def test_the_hold_can_be_lifted_and_the_order_taken(invoke: Invoke) -> None:
    seed(invoke)
    invoke("partner", "hold", "CUS-1", "--reason", "cheque bounced on the 12th")
    invoke("partner", "release", "CUS-1")
    taken = add_order(invoke, number="SO-2006")
    assert taken.exit_code == 0
    assert "SO-2006 opened for CUS-1" in taken.stdout
