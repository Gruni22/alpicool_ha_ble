"""Config flow for Alpicool BLE."""

from __future__ import annotations

import logging
from typing import Any

from bleak import BleakClient
from bleak.exc import BleakError
from bleak_retry_connector import establish_connection
import voluptuous as vol

from homeassistant.components.bluetooth import BluetoothServiceInfoBleak
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import CONF_ADDRESS, CONF_NAME
from homeassistant.core import callback

from .const import (
    CONF_BIND_ON_START,
    CONF_DUAL_ZONE_MODES,
    CONF_LEFT_NAME,
    CONF_RIGHT_NAME,
    DEFAULT_BIND_ON_START,
    DEFAULT_LEFT_NAME,
    DEFAULT_RIGHT_NAME,
    DOMAIN,
    FRIDGE_NOTIFY_UUID,
    FRIDGE_RW_CHARACTERISTIC_UUID,
)
from .entity import get_option

_LOGGER = logging.getLogger(__name__)

# Every Alpicool-protocol fridge offers the GATT service 0x1234 with these
# characteristics, whatever it puts in its advertisement.
FRIDGE_SERVICE_UUID = "00001234-0000-1000-8000-00805f9b34fb"


async def async_has_fridge_service(
    discovery_info: BluetoothServiceInfoBleak,
) -> bool | None:
    """Return whether a discovered device offers the fridge GATT service.

    True/False when the device could be checked, None when it could not be
    reached (e.g. the phone app is connected), so the caller can decide.
    """
    if FRIDGE_SERVICE_UUID in (u.lower() for u in discovery_info.service_uuids):
        return True
    try:
        client = await establish_connection(
            BleakClient,
            discovery_info.device,
            discovery_info.name or discovery_info.address,
            max_attempts=1,
        )
    except (BleakError, TimeoutError) as err:
        _LOGGER.debug("Could not check %s: %s", discovery_info.address, err)
        return None
    try:
        return (
            client.services.get_characteristic(FRIDGE_RW_CHARACTERISTIC_UUID)
            is not None
            and client.services.get_characteristic(FRIDGE_NOTIFY_UUID) is not None
        )
    finally:
        await client.disconnect()


def normalize_ble_address(addr: str) -> str | None:
    """Normalize BLE address to format XX:XX:XX:XX:XX:XX or return None if invalid."""
    addr = addr.replace("-", "").replace(":", "").lower()
    if len(addr) != 12 or not all(c in "0123456789abcdef" for c in addr):
        return None
    return ":".join(addr[i : i + 2] for i in range(0, 12, 2)).upper()


class AlpicoolConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Alpicool BLE."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize the config flow."""
        self._discovery_info: BluetoothServiceInfoBleak | None = None

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> AlpicoolOptionsFlow:
        """Return the options flow."""
        return AlpicoolOptionsFlow()

    async def async_step_bluetooth(
        self, discovery_info: BluetoothServiceInfoBleak
    ) -> ConfigFlowResult:
        """Handle discovery via Bluetooth."""
        await self.async_set_unique_id(discovery_info.address)
        self._abort_if_unique_id_configured()

        # The advertisement matchers are broad (0xFFF0 is used by many BLE
        # modules), so only offer devices that really have the fridge service.
        if await async_has_fridge_service(discovery_info) is False:
            return self.async_abort(reason="not_supported")

        self._discovery_info = discovery_info
        self.context["title_placeholders"] = {"name": discovery_info.name}
        return await self.async_step_user()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the user step to finish setup."""
        errors: dict[str, str] = {}

        if user_input is not None:
            raw_address = user_input.get(CONF_ADDRESS)
            normalized_address = (
                normalize_ble_address(raw_address)
                if isinstance(raw_address, str)
                else None
            )

            if not normalized_address:
                errors["base"] = "invalid_address"
            else:
                name = user_input.get(CONF_NAME) or normalized_address

                await self.async_set_unique_id(normalized_address)
                self._abort_if_unique_id_configured()

                return self.async_create_entry(
                    title=name,
                    data={
                        CONF_ADDRESS: normalized_address,
                        CONF_NAME: name,
                        CONF_DUAL_ZONE_MODES: user_input.get(
                            CONF_DUAL_ZONE_MODES, False
                        ),
                        CONF_BIND_ON_START: user_input.get(
                            CONF_BIND_ON_START, DEFAULT_BIND_ON_START
                        ),
                    },
                )

        default_name = (
            self._discovery_info.name if self._discovery_info else "Alpicool Fridge"
        )
        default_address = self._discovery_info.address if self._discovery_info else ""
        if user_input is not None:
            default_address = user_input.get(CONF_ADDRESS, default_address)
            default_name = user_input.get(CONF_NAME, default_name)

        data_schema = vol.Schema(
            {
                vol.Required(CONF_ADDRESS, default=default_address): str,
                vol.Optional(CONF_NAME, default=default_name): str,
                vol.Optional(CONF_DUAL_ZONE_MODES, default=False): bool,
                vol.Optional(CONF_BIND_ON_START, default=DEFAULT_BIND_ON_START): bool,
            }
        )

        return self.async_show_form(
            step_id="user",
            data_schema=data_schema,
            errors=errors,
        )


class AlpicoolOptionsFlow(OptionsFlow):
    """Handle changing settings of an already configured fridge."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage the options."""
        if user_input is not None:
            return self.async_create_entry(data=user_input)

        entry = self.config_entry
        data_schema = vol.Schema(
            {
                vol.Optional(
                    CONF_DUAL_ZONE_MODES,
                    default=get_option(entry, CONF_DUAL_ZONE_MODES, False),
                ): bool,
                vol.Optional(
                    CONF_BIND_ON_START,
                    default=get_option(
                        entry, CONF_BIND_ON_START, DEFAULT_BIND_ON_START
                    ),
                ): bool,
                vol.Optional(
                    CONF_LEFT_NAME,
                    default=get_option(entry, CONF_LEFT_NAME, DEFAULT_LEFT_NAME),
                ): str,
                vol.Optional(
                    CONF_RIGHT_NAME,
                    default=get_option(entry, CONF_RIGHT_NAME, DEFAULT_RIGHT_NAME),
                ): str,
            }
        )

        return self.async_show_form(step_id="init", data_schema=data_schema)
