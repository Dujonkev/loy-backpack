"""Capteur « à portée » : le sac est-il visible en Bluetooth ?"""

from __future__ import annotations

from homeassistant.components import bluetooth
from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import LoyConfigEntry
from .entity import LoyEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: LoyConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([LoyPresenceSensor(entry.runtime_data, "a_portee")])


class LoyPresenceSensor(LoyEntity, BinarySensorEntity):
    """Allumé quand un adaptateur ou un proxy Bluetooth voit le sac."""

    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        address = self.backpack.address
        self._attr_is_on = bluetooth.async_address_present(self.hass, address, connectable=True)

        @callback
        def _seen(_info, _change) -> None:
            if not self._attr_is_on:
                self._attr_is_on = True
                self.async_write_ha_state()

        @callback
        def _gone(_info) -> None:
            self._attr_is_on = False
            self.async_write_ha_state()

        self.async_on_remove(
            bluetooth.async_register_callback(
                self.hass,
                _seen,
                bluetooth.BluetoothCallbackMatcher(address=address, connectable=True),
                bluetooth.BluetoothScanningMode.PASSIVE,
            )
        )
        self.async_on_remove(
            bluetooth.async_track_unavailable(self.hass, _gone, address, connectable=True)
        )
