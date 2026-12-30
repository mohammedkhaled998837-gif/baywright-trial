"""`bay report credit-hold-aging`: who was stopped by hand and for how long."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from tests.conftest import Invoke, seed_open_order

TODAY = datetime.now(tz=timezone.utc).date()
LATER = (TODAY + timedelta(days=9)).isoformat()


def test_a_manual_hold_is_listed_with_its_age(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "hold", "CUS-1", "--reason", "cheque bounced")
    payload = json.loads(invoke("--json", "report", "credit-hold-aging", "--as-of", LATER).stdout)
    assert payload["customers"] == 1
    row = payload["rows"][0]
    assert row["customer"] == "CUS-1"
    assert row["days_held"] == 9
    assert row["reason"] == "cheque bounced"
    assert payload["oldest"] == 9
    printed = invoke("report", "credit-hold-aging", "--as-of", LATER)
    assert "1 customers held by hand, oldest 9 days" in printed.stdout


def test_no_hold_says_so(invoke: Invoke) -> None:
    seed_open_order(invoke)
    printed = invoke("report", "credit-hold-aging")
    assert "no customer is on a manual credit hold" in printed.stdout


def test_a_released_hold_leaves_the_page(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "hold", "CUS-1", "--reason", "cheque bounced")
    invoke("partner", "release", "CUS-1")
    payload = json.loads(invoke("--json", "report", "credit-hold-aging").stdout)
    assert payload["customers"] == 0


def test_the_page_can_be_written_as_csv(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "hold", "CUS-1", "--reason", "cheque bounced")
    written = invoke("report", "credit-hold-aging", "--csv", "-")
    assert written.stdout.splitlines()[0] == "CUSTOMER,NAME,HELD ON,DAYS,REVIEW,REASON"
    assert "CUS-1" in written.stdout
