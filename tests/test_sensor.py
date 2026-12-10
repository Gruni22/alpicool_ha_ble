"""Tests for the Alpicool sensor entities."""

from unittest.mock import AsyncMock, MagicMock

from homeassistant.const import EntityCategory
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.alpicool_ble.const import DOMAIN
from custom_components.alpicool_ble.sensor import (
    SENSORS,
    AlpicoolSensor,
    async_setup_entry,
)


ADDRESS = "AA:BB:CC:DD:EE:FF"


def _entry() -> MockConfigEntry:
    return MockConfigEntry(
        domain=DOMAIN, data={"address": ADDRESS, "name": "Fridge"}, options={}
    )


def _api(**status) -> MagicMock:
    api = MagicMock()
    api.status = status
    api.is_available = True
    api.is_fahrenheit = False
    api.async_set_values = AsyncMock()
    api.update_status = AsyncMock(return_value=True)
    return api


# --- Voltage keeps its tenth ----------------------------------------------


def test_battery_voltage_is_shown_with_one_decimal() -> None:
    """The fridge reports 14.6 V; the UI must not round it to 15 V."""
    sensor = AlpicoolSensor(
        _entry(),
        _api(bat_vol_int=14, bat_vol_dec=6),
        "battery_voltage",
        SENSORS["battery_voltage"],
    )
    assert sensor.native_value == 14.6
    assert sensor.suggested_display_precision == 1


async def test_running_status_is_exposed_as_a_raw_diagnostic() -> None:
    """Normal platform setup exposes status codes without guessing their meaning."""
    entry = _entry()
    api = _api(running_status=0)
    hass = MagicMock()
    hass.data = {DOMAIN: {entry.entry_id: api}}
    added = []

    await async_setup_entry(hass, entry, added.extend)

    matches = [e for e in added if e.unique_id == f"{ADDRESS}_running_status"]
    assert len(matches) == 1
    sensor = matches[0]
    assert sensor.name == "Running Status"
    assert sensor.entity_category == EntityCategory.DIAGNOSTIC
    assert sensor.device_class is None
    assert sensor.native_unit_of_measurement is None
    assert sensor.state_class is None

    for value in (0, 1, 2, 3, 255):
        api.status = {"running_status": value}
        assert sensor.native_value == value
        assert type(sensor.native_value) is int

    api.status = {"powered_on": True}
    assert sensor.native_value is None

    api.status = {"running_status": 2}
    api.is_available = False
    assert not sensor.available
    assert sensor.native_value is None
