"""Entité image : aperçu en direct de l'écran 64×64 du sac."""

from __future__ import annotations

from functools import lru_cache

from homeassistant.components.image import ImageEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from . import LoyConfigEntry, render
from .device import LoyBackpack
from .entity import LoyEntity

PARALLEL_UPDATES = 0


@lru_cache(maxsize=1)
def _blank_gif() -> bytes:
    """GIF noir 64×64 affiché tant qu'aucune image n'a encore été envoyée."""
    return render.render_color((0, 0, 0))


async def async_setup_entry(
    hass: HomeAssistant,
    entry: LoyConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([LoyScreenPreviewImage(hass, entry.runtime_data)])


class LoyScreenPreviewImage(LoyEntity, ImageEntity):
    """Aperçu en direct du dernier GIF envoyé sur l'écran 64×64 du sac."""

    _attr_content_type = "image/gif"

    def __init__(self, hass: HomeAssistant, backpack: LoyBackpack) -> None:
        ImageEntity.__init__(self, hass)
        LoyEntity.__init__(self, backpack, "apercu")
        self._attr_image_last_updated = backpack.last_gif_updated or dt_util.utcnow()

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self.backpack.add_listener(self._handle_backpack_update))

    @callback
    def _handle_backpack_update(self) -> None:
        if self.backpack.last_gif_updated is not None:
            self._attr_image_last_updated = self.backpack.last_gif_updated
        self.async_write_ha_state()

    async def async_image(self) -> bytes | None:
        if self.backpack.last_gif is not None:
            return self.backpack.last_gif
        return await self.hass.async_add_executor_job(_blank_gif)
