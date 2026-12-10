"""Interrupteur « Mode livraison » : sushi + heure, mis à jour chaque minute."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.core import CALLBACK_TYPE, HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_track_time_change
from homeassistant.util import dt as dt_util

from . import LoyConfigEntry, render
from .const import DOMAIN
from .device import BackpackError
from .entity import LoyEntity

_LOGGER = logging.getLogger(__name__)
PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: LoyConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([LoyDeliverySwitch(entry.runtime_data, "mode_livraison")])


class LoyDeliverySwitch(LoyEntity, SwitchEntity):
    """Affiche « Livraison » avec un sushi, puis l'heure, rafraîchie chaque minute."""

    _unsub: CALLBACK_TYPE | None = None

    @property
    def is_on(self) -> bool:
        return self._unsub is not None

    async def _push(self, _now=None) -> None:
        gif = await self.hass.async_add_executor_job(
            render.render_delivery, dt_util.now().strftime("%H:%M")
        )
        try:
            await self.backpack.async_send_gif(gif, 0, "mode livraison")
        except BackpackError as err:
            if _now is None:
                raise HomeAssistantError(
                    translation_domain=DOMAIN,
                    translation_key="communication_error",
                    translation_placeholders={"error": str(err)},
                ) from err
            # En tournée, le sac peut sortir de portée : on réessaie la minute suivante.
            _LOGGER.debug("Mode livraison : envoi impossible : %s", err)

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._push()
        if self._unsub is None:
            self._unsub = async_track_time_change(self.hass, self._push, second=0)
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs: Any) -> None:
        self._stop()
        self.async_write_ha_state()
        try:
            await self.backpack.async_clear()
        except BackpackError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="communication_error",
                translation_placeholders={"error": str(err)},
            ) from err

    def _stop(self) -> None:
        if self._unsub:
            self._unsub()
            self._unsub = None

    async def async_will_remove_from_hass(self) -> None:
        self._stop()
