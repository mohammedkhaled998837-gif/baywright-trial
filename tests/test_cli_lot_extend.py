"""`bay lot extend`: a corrected expiry date on one lot."""

from __future__ import annotations

import json

from tests.conftest import Invoke, seed_open_order


def test_a_lot_takes_a_new_expiry_date(invoke: Invoke) -> None:
    seed_open_order(invoke)
    extended = json.loads(
        invoke("--json", "lot", "extend", "L-1", "--expires", "2027-12-31").stdout
    )
    assert extended["code"] == "L-1"
    assert extended["expires_on"] == "2027-12-31"
    shown = json.loads(invoke("--json", "lot", "show", "L-1").stdout)
    assert shown["expires_on"] == "2027-12-31"
    printed = invoke("lot", "extend", "L-1", "--expires", "2027-12-31")
    assert printed.exit_code == 0
    assert "now expires 2027-12-31" in printed.stdout


def test_a_second_correction_replaces_the_first(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("lot", "extend", "L-1", "--expires", "2027-12-31")
    second = json.loads(invoke("--json", "lot", "extend", "L-1", "--expires", "2028-01-31").stdout)
    assert second["expires_on"] == "2028-01-31"
    shown = json.loads(invoke("--json", "lot", "show", "L-1").stdout)
    assert shown["expires_on"] == "2028-01-31"


def test_a_date_that_is_not_a_date_is_refused(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("lot", "extend", "L-1", "--expires", "31/12/2027")
    assert result.exit_code != 0
    assert "YYYY-MM-DD" in result.stderr


def test_an_unknown_lot_is_refused(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("lot", "extend", "L-404", "--expires", "2027-12-31")
    assert result.exit_code != 0
