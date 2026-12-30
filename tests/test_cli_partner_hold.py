"""A hold somebody puts on a customer: the decision, the reason, and the way out."""

from __future__ import annotations

import json

from tests.conftest import Invoke


def seed(invoke: Invoke) -> None:
    invoke("init")
    invoke("partner", "add", "--code", "CUS-1", "--name", "Cafe Nile", "--role", "customer")


def test_a_hold_is_recorded_with_the_reason_it_went_on(invoke: Invoke) -> None:
    seed(invoke)
    held = invoke("partner", "hold", "CUS-1", "--reason", "cheque bounced on the 12th")
    assert held.exit_code == 0
    assert "CUS-1 is on credit hold" in held.stdout
    assert "cheque bounced" in held.stdout
    payload = json.loads(invoke("--json", "partner", "show", "CUS-1").stdout)
    assert payload["credit_hold_reason"] == "cheque bounced on the 12th"
    assert payload["credit_hold_at"] is not None


def test_a_hold_with_no_reason_is_refused(invoke: Invoke) -> None:
    seed(invoke)
    blank = invoke("partner", "hold", "CUS-1", "--reason", "   ")
    assert blank.exit_code == 1
    assert "a hold needs a reason" in blank.stderr
    payload = json.loads(invoke("--json", "partner", "show", "CUS-1").stdout)
    assert payload["credit_hold_at"] is None


def test_releasing_lifts_the_hold_and_the_record_says_so(invoke: Invoke) -> None:
    seed(invoke)
    invoke("partner", "hold", "CUS-1", "--reason", "cheque bounced on the 12th")
    released = invoke("partner", "release", "CUS-1")
    assert released.exit_code == 0
    assert "no longer on hold" in released.stdout
    payload = json.loads(invoke("--json", "partner", "show", "CUS-1").stdout)
    assert payload["credit_hold_at"] is None
    assert payload["credit_hold_reason"] is None


def test_releasing_a_customer_who_is_not_held_is_not_an_error(invoke: Invoke) -> None:
    seed(invoke)
    again = invoke("partner", "release", "CUS-1")
    assert again.exit_code == 0
    assert "no longer on hold" in again.stdout


def test_holding_again_replaces_the_reason_that_stands(invoke: Invoke) -> None:
    seed(invoke)
    invoke("partner", "hold", "CUS-1", "--reason", "cheque bounced on the 12th")
    invoke("partner", "hold", "CUS-1", "--reason", "no answer for a fortnight")
    payload = json.loads(invoke("--json", "partner", "show", "CUS-1").stdout)
    assert payload["credit_hold_reason"] == "no answer for a fortnight"


def test_an_unknown_customer_cannot_be_held(invoke: Invoke) -> None:
    seed(invoke)
    missing = invoke("partner", "hold", "CUS-9", "--reason", "cheque bounced")
    assert missing.exit_code == 2
    assert "no partner has this code" in missing.stderr


def test_a_hold_can_carry_the_day_it_should_be_reviewed(invoke: Invoke) -> None:
    seed(invoke)
    invoke(
        "partner",
        "hold",
        "CUS-1",
        "--reason",
        "cheque bounced on the 12th",
        "--review-on",
        "2027-01-15",
    )
    payload = json.loads(invoke("--json", "partner", "show", "CUS-1").stdout)
    assert payload["credit_hold_review_on"] == "2027-01-15"


def test_releasing_a_hold_clears_the_review_day_too(invoke: Invoke) -> None:
    seed(invoke)
    invoke(
        "partner",
        "hold",
        "--reason",
        "cheque bounced",
        "--review-on",
        "2027-01-15",
        "CUS-1",
    )
    invoke("partner", "release", "CUS-1")
    payload = json.loads(invoke("--json", "partner", "show", "CUS-1").stdout)
    assert payload["credit_hold_review_on"] is None
