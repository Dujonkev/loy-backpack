"""Bouton : remettre l'animation d'origine du sac."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import LoyConfigEntry, render
from .const import DEFAULT_SIGNAL_DURATION, DOMAIN
from .device import BackpackError
from .entity import LoyEntity
from .render import SIGNAL_DIRECTIONS

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: LoyConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    backpack = entry.runtime_data
    async_add_entities(
        [
            LoyClearButton(backpack, "effacer"),
            *(LoySignalButton(backpack, f"clignotant_{d}", d) for d in SIGNAL_DIRECTIONS),
        ]
    )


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


class LoySignalButton(LoyEntity, ButtonEntity):
    """Clignotant (gauche, droite, détresse) pendant quelques secondes."""

    def __init__(self, backpack, key: str, direction: str) -> None:
        super().__init__(backpack, key)
        self._direction = direction

    async def async_press(self) -> None:
        gif = await self.hass.async_add_executor_job(
            render.render_turn_signal, self._direction
        )
        try:
            await self.backpack.async_send_gif(
                gif, DEFAULT_SIGNAL_DURATION, f"clignotant {self._direction}"
            )
        except BackpackError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="communication_error",
                translation_placeholders={"error": str(err)},
            ) from err
