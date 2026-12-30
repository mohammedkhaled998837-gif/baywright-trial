"""Master data shapes: what each record accepts and what it refuses."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from baywright.errors import InputError
from baywright.quantity import Quantity
from baywright.spec.base import validate_spec
from baywright.spec.enums import (
    HandlingClass,
    LotStatus,
    PartnerRole,
    StorageRequirement,
    UnitOfMeasure,
)
from baywright.spec.item import ItemSpec
from baywright.spec.location import LocationSpec
from baywright.spec.lot import LotSpec
from baywright.spec.partner import PartnerSpec

RECEIVED = datetime(2026, 3, 1, 9, 0, tzinfo=timezone.utc)


def item(**overrides: object) -> ItemSpec:
    values: dict[str, object] = {"sku": "bolt-m8", "name": "Hex bolt M8"}
    values.update(overrides)
    return validate_spec(ItemSpec, **values)


def location(**overrides: object) -> LocationSpec:
    values: dict[str, object] = {
        "code": "a-01-01",
        "aisle": 1,
        "bay": 1,
        "level": 1,
        "capacity": Quantity.parse("500"),
    }
    values.update(overrides)
    return validate_spec(LocationSpec, **values)


def test_an_item_normalises_its_sku_and_name() -> None:
    spec = item(sku="  bolt-m8  ", name="  Hex   bolt  M8 ")
    assert spec.sku == "BOLT-M8"
    assert spec.name == "Hex bolt M8"
    assert spec.uom is UnitOfMeasure.EACH
    assert spec.storage_requirement is StorageRequirement.AMBIENT
    assert spec.handling_class is HandlingClass.STANDARD


@pytest.mark.parametrize("sku", ["", "-LEAD", ".DOT", "has space", "slash/es", "a" * 40])
def test_an_invalid_sku_is_refused(sku: str) -> None:
    with pytest.raises(InputError):
        item(sku=sku)


def test_a_case_item_needs_a_case_size() -> None:
    with pytest.raises(InputError) as caught:
        item(uom="case")
    assert caught.value.code == "input"


def test_a_case_size_on_a_non_case_item_is_refused() -> None:
    with pytest.raises(InputError):
        item(uom="each", units_per_case=12)


def test_a_case_item_keeps_its_case_size() -> None:
    assert item(uom="case", units_per_case=12).units_per_case == 12


def test_a_perishable_item_reports_itself() -> None:
    assert item(shelf_life_days=30).is_perishable
    assert not item().is_perishable


def test_an_unknown_field_is_refused() -> None:
    with pytest.raises(InputError):
        item(colour="red")


def test_a_location_normalises_its_code_and_renders_a_coordinate() -> None:
    spec = location(code="a-01-02", aisle=1, bay=1, level=2)
    assert spec.code == "A-01-02"
    assert spec.coordinate == "01-01-02"
    assert spec.max_lots == 1
    assert spec.allow_mixed_lots is True


def test_a_location_capacity_must_be_positive() -> None:
    with pytest.raises(InputError):
        location(capacity=Quantity.zero())


def test_forbidding_mixed_lots_allows_exactly_one_lot() -> None:
    with pytest.raises(InputError):
        location(allow_mixed_lots=False, max_lots=2)
    assert location(allow_mixed_lots=False, max_lots=1).max_lots == 1


def test_a_location_may_declare_its_environment() -> None:
    spec = location(storage_requirement="chilled")
    assert spec.storage_requirement is StorageRequirement.CHILLED


def test_a_non_storage_kind_does_not_store_stock() -> None:
    assert location(kind="receiving").kind.stores_stock is False
    assert location(kind="pick").kind.stores_stock is True


def test_a_partner_keeps_one_of_each_role() -> None:
    spec = validate_spec(
        PartnerSpec,
        code="sup-1",
        name="Northwind",
        roles=("supplier", "carrier", "supplier"),
    )
    assert spec.code == "SUP-1"
    assert spec.roles == (PartnerRole.CARRIER, PartnerRole.SUPPLIER)
    assert spec.has_role(PartnerRole.SUPPLIER)


def test_a_partner_needs_at_least_one_role() -> None:
    with pytest.raises(InputError):
        validate_spec(PartnerSpec, code="SUP-1", name="Northwind", roles=())


def test_a_partner_email_is_normalised_and_checked() -> None:
    spec = validate_spec(
        PartnerSpec, code="SUP-1", name="Northwind", roles=("supplier",), email=" A@B.CO "
    )
    assert spec.email == "a@b.co"
    with pytest.raises(InputError):
        validate_spec(
            PartnerSpec, code="SUP-1", name="Northwind", roles=("supplier",), email="not-an-email"
        )


def lot(**overrides: object) -> LotSpec:
    values: dict[str, object] = {"code": "L-1", "item_id": "itm_1", "received_at": RECEIVED}
    values.update(overrides)
    return validate_spec(LotSpec, **values)


def test_a_lot_defaults_to_available() -> None:
    spec = lot()
    assert spec.status is LotStatus.AVAILABLE
    assert spec.expires_at is None
    assert spec.is_expiring is False


def test_expiry_must_follow_receipt() -> None:
    with pytest.raises(InputError):
        lot(expires_at=RECEIVED - timedelta(days=1))
    with pytest.raises(InputError):
        lot(expires_at=RECEIVED)
    assert lot(expires_at=RECEIVED + timedelta(days=30)).is_expiring


def test_a_lot_timestamp_needs_a_timezone() -> None:
    with pytest.raises(InputError):
        lot(received_at=datetime(2026, 3, 1, 9, 0))  # noqa: DTZ001 - the naive value is the case
