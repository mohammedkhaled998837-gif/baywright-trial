"""
The bad-address report: partners whose email cannot be sent to.

The book refuses an address that is not one, so a bad address only appears through an
import, a restore or a hand edit. The tests build that world directly.
"""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from baywright.store import partners, partners_email_invalid
from tests.conftest import Invoke


class FakeTx:
    """A transaction the report never queries directly."""


def _world(monkeypatch: pytest.MonkeyPatch, emails: list[str | None]) -> None:
    monkeypatch.setattr(
        partners,
        "list_partners",
        lambda *_a, **_k: [
            SimpleNamespace(code=f"P-{index}", name=f"Partner {index}", email=email)
            for index, email in enumerate(emails)
        ],
    )


def test_an_address_with_no_at_sign_is_listed(monkeypatch: pytest.MonkeyPatch) -> None:
    _world(monkeypatch, ["cafe-nile.example", "orders@cafe.example"])
    found = partners_email_invalid.bad_addresses(FakeTx())  # type: ignore[arg-type]
    assert [(row.code, row.address) for row in found] == [("P-0", "cafe-nile.example")]


def test_an_address_with_two_at_signs_is_listed(monkeypatch: pytest.MonkeyPatch) -> None:
    _world(monkeypatch, ["a@b@c.example"])
    assert len(partners_email_invalid.bad_addresses(FakeTx())) == 1  # type: ignore[arg-type]


def test_an_address_with_no_dot_in_the_domain_is_listed(monkeypatch: pytest.MonkeyPatch) -> None:
    _world(monkeypatch, ["orders@localhost"])
    assert len(partners_email_invalid.bad_addresses(FakeTx())) == 1  # type: ignore[arg-type]


def test_a_good_address_is_not_listed(monkeypatch: pytest.MonkeyPatch) -> None:
    _world(monkeypatch, ["orders@cafe.example", None])
    assert partners_email_invalid.bad_addresses(FakeTx()) == []  # type: ignore[arg-type]


def test_the_page_lists_a_bad_address(invoke: Invoke, monkeypatch: pytest.MonkeyPatch) -> None:
    _world(monkeypatch, ["nope"])
    invoke("init")
    report = json.loads(invoke("--json", "report", "partners-email-invalid").stdout)
    assert report["count"] == 1
    assert report["addresses"][0]["address"] == "nope"
    result = invoke("report", "partners-email-invalid")
    assert "1 partner addresses cannot be sent to" in result.stdout


def test_a_book_with_no_partner_says_every_address_is_good(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "partners-email-invalid")
    assert result.exit_code == 0
    assert "every partner address can be sent to" in result.stdout


def test_the_rows_write_to_csv(
    invoke: Invoke, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _world(monkeypatch, ["nope"])
    invoke("init")
    target = tmp_path / "bad.csv"
    result = invoke("report", "partners-email-invalid", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "CODE,NAME,ADDRESS"
