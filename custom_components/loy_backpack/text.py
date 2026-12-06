"""Entité texte : taper un message dans le tableau de bord l'affiche sur le sac."""

from __future__ import annotations

from homeassistant.components.text import TextEntity
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import LoyConfigEntry, render
from .const import (
    CONF_DURATION,
    CONF_TEXT_COLOR,
    CONF_TITLE_COLOR,
    DEFAULT_DURATION,
    DEFAULT_TEXT_COLOR,
    DEFAULT_TITLE_COLOR,
    DOMAIN,
)
from .device import BackpackError
from .entity import LoyEntity

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: LoyConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([LoyMessageText(entry)])


class LoyMessageText(LoyEntity, TextEntity):
    """Message affiché sur l'écran (vide = animation d'origine)."""

    _attr_native_min = 0
    _attr_native_max = 255

    def __init__(self, entry: LoyConfigEntry) -> None:
        super().__init__(entry.runtime_data, "message")
        self._entry = entry

    @property
    def native_value(self) -> str:
        return self.backpack.last_message or ""

    async def async_set_value(self, value: str) -> None:
        options = self._entry.options
        try:
            if not value.strip():
                await self.backpack.async_clear()
                return
            try:
                gif = await self.hass.async_add_executor_job(
                    lambda: render.render_text(
                        value,
                        text_color=options.get(CONF_TEXT_COLOR, DEFAULT_TEXT_COLOR),
                        title_color=options.get(CONF_TITLE_COLOR, DEFAULT_TITLE_COLOR),
                    )
                )
            except ValueError as err:
                raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="invalid_content",
                translation_placeholders={"error": str(err)},
            ) from err
            await self.backpack.async_send_gif(
                gif, options.get(CONF_DURATION, DEFAULT_DURATION), value.strip()
            )
        except BackpackError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="communication_error",
                translation_placeholders={"error": str(err)},
            ) from err
