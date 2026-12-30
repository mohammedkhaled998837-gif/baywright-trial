"""`bay report calls --numbers`: the number to ring each customer on."""

from __future__ import annotations

import json

from tests.conftest import Invoke
from tests.test_cli_report_calls import LATER, an_invoice


def _a_late_bill(invoke: Invoke) -> None:
    an_invoice(invoke, terms=7)


def test_the_number_appears_when_it_is_asked_for(invoke: Invoke) -> None:
    _a_late_bill(invoke)
    invoke("partner", "phone", "CUS-1", "--phone", "01061998837")
    printed = invoke("report", "calls", "--as-of", LATER, "--numbers")
    assert "NUMBER" in printed.stdout
    assert "01061998837" in printed.stdout
    plain = invoke("report", "calls", "--as-of", LATER)
    assert "NUMBER" not in plain.stdout


def test_json_carries_the_number_always(invoke: Invoke) -> None:
    _a_late_bill(invoke)
    invoke("partner", "phone", "CUS-1", "--phone", "01061998837")
    payload = json.loads(invoke("--json", "report", "calls", "--as-of", LATER).stdout)
    assert payload["calls"][0]["phone"] == "01061998837"


def test_a_call_with_no_number_is_counted(invoke: Invoke) -> None:
    _a_late_bill(invoke)
    printed = invoke("report", "calls", "--as-of", LATER)
    assert "have no number to ring" in printed.stdout


def test_csv_carries_the_number_when_asked(invoke: Invoke) -> None:
    _a_late_bill(invoke)
    invoke("partner", "phone", "CUS-1", "--phone", "01061998837")
    written = invoke("report", "calls", "--as-of", LATER, "--numbers", "--csv", "-")
    assert written.stdout.splitlines()[0].startswith("INVOICE,CUSTOMER,NUMBER")
    assert "01061998837" in written.stdout
