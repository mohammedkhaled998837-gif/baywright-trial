"""The quarantine page: the stock that is not for sale, and why."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_an_empty_page_says_nothing_is_out_of_circulation(invoke: Invoke) -> None:
    seed_open_order(invoke)
    printed = invoke("report", "quarantine")
    assert printed.exit_code == 0
    assert "nothing is held or rejected" in printed.stdout


def test_a_held_lot_is_listed_with_its_reason_and_quantity(invoke: Invoke) -> None:
    seed_open_order(invoke)
    held = invoke("lot", "hold", "L-1", "--reason", "pallet damaged in transit")
    assert held.exit_code == 0
    assert "pallet damaged" in held.stdout
    found = json.loads(invoke("--json", "report", "quarantine").stdout)
    assert found["held"] == 1
    assert found["rejected"] == 0
    entry = found["lots"][0]
    assert entry["lot"] == "L-1"
    assert entry["item"] == "MILK-1"
    assert entry["reason"] == "pallet damaged in transit"
    assert entry["quantity"] == "10"
    printed = invoke("report", "quarantine")
    assert "L-1" in printed.stdout
    assert "pallet damaged" in printed.stdout
    assert "1 held" in printed.stdout


def test_a_held_lot_is_no_longer_available_to_allocate(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("lot", "hold", "L-1", "--reason", "pallet damaged in transit")
    refused = invoke("allocate", "SO-1")
    assert refused.exit_code != 0


def test_releasing_clears_the_reason_and_the_page(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("lot", "hold", "L-1", "--reason", "pallet damaged")
    released = invoke("lot", "release", "L-1")
    assert released.exit_code == 0
    assert "available again" in released.stdout
    found = json.loads(invoke("--json", "report", "quarantine").stdout)
    assert found["held"] == 0
    assert found["lots"] == []


def test_a_rejected_lot_stays_out_and_is_counted_separately(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("lot", "set-status", "L-1", "rejected")
    found = json.loads(invoke("--json", "report", "quarantine").stdout)
    assert found["rejected"] == 1
    assert found["held"] == 0
    refused = invoke("lot", "release", "L-1")
    assert refused.exit_code == 1
    assert "rejected lot is not released" in refused.stderr


def test_a_hold_with_no_reason_is_refused(invoke: Invoke) -> None:
    seed_open_order(invoke)
    blank = invoke("lot", "hold", "L-1", "--reason", "   ")
    assert blank.exit_code == 1
    assert "a hold needs a reason" in blank.stderr


def test_the_page_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    invoke("lot", "hold", "L-1", "--reason", "the paperwork, as agreed")
    target = tmp_path / "quarantine.csv"
    printed = invoke("report", "quarantine", "--csv", str(target))
    assert printed.exit_code == 0
    assert "wrote 1 rows of quarantined lots" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "LOT,ITEM,STATUS,SINCE,DAYS,QUANTITY,REASON"
    assert '"the paperwork, as agreed"' in lines[1]
