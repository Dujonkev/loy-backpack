"""Bouton : remettre l'animation d'origine du sac."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import LoyConfigEntry
from .const import DOMAIN
from .device import BackpackError
from .entity import LoyEntity

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: LoyConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([LoyClearButton(entry.runtime_data, "effacer")])


class LoyClearButton(LoyEntity, ButtonEntity):
    async def async_press(self) -> None:
        try:
            await self.backpack.async_clear()
        except BackpackError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="communication_error",
                translation_placeholders={"error": str(err)},
            ) from err
