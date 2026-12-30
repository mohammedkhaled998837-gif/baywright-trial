"""The reminder letter's refusals, where the words are decided rather than printed."""

from __future__ import annotations

from datetime import date
from types import SimpleNamespace

import pytest

from baywright.db.connection import Database
from baywright.errors import ConflictError
from baywright.money import Money
from baywright.store import dunning


def test_an_unknown_tone_is_refused(database: Database) -> None:
    with database.transaction() as tx, pytest.raises(ConflictError, match="unknown tone"):
        dunning.draft(tx, number="INV-1", as_of=date(2026, 1, 1), tone="shout")


def test_a_customer_with_no_record_is_addressed_plainly(monkeypatch: pytest.MonkeyPatch) -> None:
    """A bill with no partner behind it still gets a letter, and no invented name."""
    invoice = SimpleNamespace(
        id="id-1",
        number="INV-1",
        customer_code=None,
        voided_at=None,
        disputed_at=None,
        due_on=None,
        currency="USD",
    )
    monkeypatch.setattr(dunning.invoicing, "require_by_number", lambda *_a, **_k: invoice)
    monkeypatch.setattr(dunning.balance, "outstanding_of", lambda *_a, **_k: Money(500))
    monkeypatch.setattr(dunning.reminders, "reminders", lambda *_a, **_k: [])
    letter = dunning.draft(None, number="INV-1", as_of=date(2026, 1, 1))  # type: ignore[arg-type]
    assert letter.customer == ""
    assert "Dear the customer," in letter.body
    assert letter.due_on is None
    assert letter.days_overdue == 0


def test_a_bill_that_no_longer_wants_a_letter_is_skipped(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """One customer paying in the meantime must not stop the rest of the batch."""
    monkeypatch.setattr(
        dunning.chase_store, "unchased", lambda *_a, **_k: [SimpleNamespace(number="INV-1")]
    )

    def refuse(*_args: object, **_kwargs: object) -> object:
        raise ConflictError("this invoice owes nothing: there is nothing to ask for")

    monkeypatch.setattr(dunning, "draft", refuse)
    run = dunning.chase(
        None,  # type: ignore[arg-type]
        ids=None,  # type: ignore[arg-type]
        clock=None,  # type: ignore[arg-type]
        actor="tester",
        as_of=date(2026, 1, 1),
    )
    assert run.letters == []
    assert run.recorded == 0
