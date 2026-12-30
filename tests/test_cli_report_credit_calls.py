"""`bay report credit-calls`: who to ring about the money they hold."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from tests.conftest import Invoke, seed_open_order
from tests.test_cli_report_calls import an_invoice

TODAY = datetime.now(tz=timezone.utc).date()
SOON = (TODAY + timedelta(days=30)).isoformat()


def test_nothing_over_the_limit_says_so(invoke: Invoke) -> None:
    seed_open_order(invoke)
    printed = invoke("report", "credit-calls")
    assert "no customer is past their credit limit" in printed.stdout


def test_a_customer_over_the_limit_is_a_call(invoke: Invoke) -> None:
    an_invoice(invoke, terms=7)
    invoke("partner", "credit-limit", "CUS-1", "--amount", "1.00")
    invoke("partner", "phone", "CUS-1", "--phone", "01061998837")
    payload = json.loads(invoke("--json", "report", "credit-calls").stdout)
    assert payload["calls"] == 1
    call = payload["customers"][0]
    assert call["customer"] == "CUS-1"
    assert call["phone"] == "01061998837"
    assert call["limit"] == "1.00"
    assert float(call["over"]) > 0
    assert payload["ringable"] == 1
    printed = invoke("report", "credit-calls")
    assert "1 customers over their limit" in printed.stdout
    assert "01061998837" in printed.stdout


def test_a_customer_with_no_limit_is_not_a_call(invoke: Invoke) -> None:
    an_invoice(invoke, terms=7)
    payload = json.loads(invoke("--json", "report", "credit-calls").stdout)
    assert payload["calls"] == 0


def test_a_call_without_a_number_is_still_listed(invoke: Invoke) -> None:
    an_invoice(invoke, terms=7)
    invoke("partner", "credit-limit", "CUS-1", "--amount", "1.00")
    payload = json.loads(invoke("--json", "report", "credit-calls").stdout)
    assert payload["calls"] == 1
    assert payload["customers"][0]["phone"] is None
    assert payload["ringable"] == 0


def test_the_page_can_be_written_as_csv(invoke: Invoke) -> None:
    an_invoice(invoke, terms=7)
    invoke("partner", "credit-limit", "CUS-1", "--amount", "1.00")
    written = invoke("report", "credit-calls", "--csv", "-")
    assert written.stdout.splitlines()[0] == "CUSTOMER,NAME,NUMBER,OPEN,LIMIT,OVER"
    assert "CUS-1" in written.stdout
