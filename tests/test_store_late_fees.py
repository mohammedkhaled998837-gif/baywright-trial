"""The late-fee arithmetic on its own: rounding, and the cases that earn nothing."""

from __future__ import annotations

from baywright.money import Money
from baywright.store import late_fees


def test_the_rate_is_pro_rated_by_days_and_rounded_half_up() -> None:
    """15.00 at 1% a month for one day is half a cent, and half a cent rounds up."""
    assert late_fees.fee_for(Money(1500), days_late=1, rate_basis_points=100) == Money(1)


def test_a_bill_on_its_due_date_earns_nothing() -> None:
    assert late_fees.fee_for(Money(10_000), days_late=0, rate_basis_points=150) == Money(0)


def test_a_bill_that_owes_nothing_earns_nothing() -> None:
    assert late_fees.fee_for(Money(0), days_late=30, rate_basis_points=150) == Money(0)


def test_a_full_month_charges_exactly_the_monthly_rate() -> None:
    """30 days at 1.5% of 100.00 is 1.50, to the cent."""
    assert late_fees.fee_for(Money(10_000), days_late=30, rate_basis_points=150) == Money(150)
