"""Diagnostics du sac (adresse Bluetooth masquée)."""

from __future__ import annotations

from typing import Any

from homeassistant.components import bluetooth
from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_ADDRESS
from homeassistant.core import HomeAssistant

from . import LoyConfigEntry

TO_REDACT = {CONF_ADDRESS, "unique_id", "address"}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: LoyConfigEntry
) -> dict[str, Any]:
    backpack = entry.runtime_data
    info = bluetooth.async_last_service_info(hass, backpack.address, connectable=True)
    return {
        "entry": async_redact_data(entry.as_dict(), TO_REDACT),
        "connected": backpack.connected,
        "in_range": bluetooth.async_address_present(hass, backpack.address, connectable=True),
        "last_message": backpack.last_message,
        "last_seen": backpack.last_seen.isoformat() if backpack.last_seen else None,
        "last_transfer_duration": backpack.last_transfer_duration,
        "has_preview_gif": backpack.last_gif is not None,
        "advertisement": (
            {
                "name": info.name,
                "rssi": info.rssi,
                "source": info.source,
                "service_uuids": info.service_uuids,
                "connectable": info.connectable,
            }
            if info
            else None
        ),
    }
