"""Base commune des entités du sac."""

from __future__ import annotations

from homeassistant.helpers.device_registry import CONNECTION_BLUETOOTH, DeviceInfo
from homeassistant.helpers.entity import Entity

from .const import DOMAIN, MANUFACTURER, MODEL
from .device import LoyBackpack


class LoyEntity(Entity):
    """Entité rattachée à l'appareil « sac »."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, backpack: LoyBackpack, key: str) -> None:
        self.backpack = backpack
        self._attr_unique_id = f"{backpack.address}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, backpack.address)},
            connections={(CONNECTION_BLUETOOTH, backpack.address)},
            name=backpack.name,
            manufacturer=MANUFACTURER,
            model=MODEL,
        )

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self.backpack.add_listener(self.async_write_ha_state))
