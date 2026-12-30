"""Credit limits: how much a customer may owe before anybody has to say no."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from tests.conftest import Invoke, seed_open_order

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def test_a_limit_can_be_recorded_and_read_back(invoke: Invoke) -> None:
    seed_open_order(invoke)
    printed = invoke("partner", "credit-limit", "CUS-1", "--amount", "5000.00")
    assert printed.exit_code == 0
    assert "5000.00" in printed.stdout
    shown = json.loads(invoke("--json", "partner", "show", "CUS-1").stdout)
    assert shown["credit_limit"] == "5000.00"


def test_a_limit_can_be_cleared(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "credit-limit", "CUS-1", "--amount", "5000.00")
    cleared = invoke("partner", "credit-limit", "CUS-1", "--clear")
    assert cleared.exit_code == 0
    assert "no credit limit" in cleared.stdout
    shown = json.loads(invoke("--json", "partner", "show", "CUS-1").stdout)
    assert shown["credit_limit"] is None


def test_a_negative_limit_is_refused(invoke: Invoke) -> None:
    seed_open_order(invoke)
    refused = invoke("partner", "credit-limit", "CUS-1", "--amount", "-10.00")
    assert refused.exit_code == 1
    assert "cannot be negative" in refused.stderr


def test_a_bare_call_shows_the_limit_and_both_flags_are_refused(invoke: Invoke) -> None:
    seed_open_order(invoke)
    shown = invoke("partner", "credit-limit", "CUS-1")
    assert shown.exit_code == 0
    assert "no credit limit" in shown.stdout
    invoke("partner", "credit-limit", "CUS-1", "--amount", "250.00")
    again = invoke("partner", "credit-limit", "CUS-1")
    assert "250.00" in again.stdout
    both = invoke("partner", "credit-limit", "CUS-1", "--amount", "10.00", "--clear")
    assert both.exit_code == 2


def test_the_limit_can_be_read_and_written_as_json(invoke: Invoke) -> None:
    seed_open_order(invoke)
    written = json.loads(
        invoke("--json", "partner", "credit-limit", "CUS-1", "--amount", "750.00").stdout
    )
    assert written["credit_limit"] == "750.00"
    read = json.loads(invoke("--json", "partner", "credit-limit", "CUS-1").stdout)
    assert read["credit_limit"] == "750.00"
    cleared = json.loads(invoke("--json", "partner", "credit-limit", "CUS-1", "--clear").stdout)
    assert cleared["credit_limit"] is None


def test_a_partner_history_shows_what_changed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "credit-limit", "CUS-1", "--amount", "500.00")
    invoke("partner", "terms", "CUS-1", "--days", "30")
    found = json.loads(invoke("--json", "partner", "history", "CUS-1").stdout)
    actions = [entry["action"] for entry in found["history"]]
    assert "credit-limit" in actions
    assert "terms" in actions
    printed = invoke("partner", "history", "CUS-1")
    assert printed.exit_code == 0
    assert "ACTION" in printed.stdout
    assert "credit-limit" in printed.stdout


def test_a_partner_history_starts_at_its_creation(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "add", "--code", "CUS-2", "--name", "Second Cafe", "--role", "customer")
    found = json.loads(invoke("--json", "partner", "history", "CUS-2").stdout)
    assert [entry["action"] for entry in found["history"]] == ["partner.create"]


def test_a_customer_page_says_where_they_stand_against_the_limit(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "credit-limit", "CUS-1", "--amount", "1000.00")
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
    shown = json.loads(invoke("--json", "partner", "show", "CUS-1").stdout)
    assert shown["account"]["over_limit"] is False
    assert shown["account"]["headroom"] is not None
    printed = invoke("partner", "show", "CUS-1")
    assert "inside the limit" in printed.stdout


def test_the_customer_page_carries_their_promise_record(invoke: Invoke) -> None:
    seed_open_order(invoke)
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
    invoke("invoice", "promise", "INV-1", "--on", TOMORROW)
    printed = invoke("partner", "show", "CUS-1")
    assert "promises: 0 kept, 0 broken, 1 standing" in printed.stdout


def test_the_customer_page_gathers_the_whole_file(invoke: Invoke) -> None:
    """One screen: balance, limit, promises, disputes, calls, charges and the last payment."""
    seed_open_order(invoke)
    invoke("partner", "terms", "CUS-1", "--days", "7")
    invoke("partner", "credit-limit", "CUS-1", "--amount", "1000.00")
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
    invoke("invoice", "fee", "INV-1", "--amount", "25.00", "--reason", "late fee")
    invoke("invoice", "pay", "INV-1", "--amount", "1.00")
    page = json.loads(invoke("--json", "partner", "show", "CUS-1").stdout)
    account = page["account"]
    assert account["charged"] == "25.00"
    assert account["last_paid_on"] == TODAY.isoformat()
    assert account["disputes"] == 0
    assert account["promises"] is None
    printed = invoke("partner", "show", "CUS-1")
    assert "charged after issue: 25.00" in printed.stdout
    assert "last payment:" in printed.stdout


def test_the_customer_page_names_open_disputes_and_calls(invoke: Invoke) -> None:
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
    printed = invoke("partner", "show", "CUS-1")
    assert "disputes: 1 open" in printed.stdout
    page = json.loads(invoke("--json", "partner", "show", "CUS-1").stdout)
    assert page["account"]["disputes"] == 1
