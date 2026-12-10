"""Entité notify : chaque notification s'affiche sur l'écran du sac."""

from __future__ import annotations

from typing import Any

from homeassistant.components.notify import NotifyEntity, NotifyEntityFeature
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from PIL import Image

from . import LoyConfigEntry, render
from .const import (
    CONF_DURATION,
    CONF_TEXT_COLOR,
    CONF_TITLE_COLOR,
    DEFAULT_DURATION,
    DEFAULT_SIGNAL_DURATION,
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
    async_add_entities([LoyNotifyEntity(entry)])


class LoyNotifyEntity(LoyEntity, NotifyEntity):
    """Écran du sac vu comme une cible de notification."""

    _attr_supported_features = NotifyEntityFeature.TITLE

    def __init__(self, entry: LoyConfigEntry) -> None:
        super().__init__(entry.runtime_data, "ecran")
        self._entry = entry

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "connecte": self.backpack.connected,
            "message_affiche": self.backpack.last_message,
        }

    def _opt(self, key: str, default):
        return self._entry.options.get(key, default)

    async def _send(self, job, *args, duration: float | None, label: str) -> None:
        if duration is None:
            duration = self._opt(CONF_DURATION, DEFAULT_DURATION)
        try:
            gif = await self.hass.async_add_executor_job(job, *args)
        except ValueError as err:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="invalid_content",
                translation_placeholders={"error": str(err)},
            ) from err
        try:
            await self.backpack.async_send_gif(gif, duration, label)
        except BackpackError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="communication_error",
                translation_placeholders={"error": str(err)},
            ) from err

    # Action standard notify.send_message
    async def async_send_message(self, message: str, title: str | None = None) -> None:
        await self.async_show_text(texte=message, titre=title)

    # Actions loy_backpack.*
    async def async_show_text(
        self,
        texte: str,
        titre: str | None = None,
        couleur=None,
        couleur_fond=None,
        duree: float | None = None,
        defilement: bool | None = None,
    ) -> None:
        await self._send(
            lambda: render.render_text(
                texte,
                title=titre,
                text_color=couleur or self._opt(CONF_TEXT_COLOR, DEFAULT_TEXT_COLOR),
                title_color=self._opt(CONF_TITLE_COLOR, DEFAULT_TITLE_COLOR),
                background=couleur_fond or (0, 0, 0),
                scroll=defilement,
            ),
            duration=duree,
            label=f"{titre} : {texte}" if titre else texte,
        )

    async def async_show_color(self, couleur, duree: float | None = None) -> None:
        await self._send(render.render_color, couleur, duration=duree, label="couleur")

    async def async_show_image(self, chemin: str, duree: float | None = None) -> None:
        if not self.hass.config.is_allowed_path(chemin):
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="path_not_allowed",
                translation_placeholders={"path": chemin},
            )

        def _load() -> bytes:
            try:
                with Image.open(chemin) as img:
                    return render.render_static_image(img)
            except (OSError, Image.UnidentifiedImageError) as err:
                raise ValueError(f"Image illisible : {err}") from err

        await self._send(_load, duration=duree, label=chemin)

    async def async_turn_signal(
        self, direction: str, couleur=None, duree: float | None = None
    ) -> None:
        """Clignotant gauche / droite ou feux de détresse."""
        await self._send(
            render.render_turn_signal,
            direction,
            couleur or render.SIGNAL_COLOR,
            duration=DEFAULT_SIGNAL_DURATION if duree is None else duree,
            label=f"clignotant {direction}",
        )

    async def async_show_rotation(
        self,
        messages: list[str],
        duree_page: float = 4,
        couleur=None,
        couleur_fond=None,
        duree: float | None = None,
    ) -> None:
        """Plusieurs messages qui tournent en boucle (« Titre | texte »)."""
        await self._send(
            lambda: render.render_rotation(
                messages,
                page_seconds=duree_page,
                text_color=couleur or self._opt(CONF_TEXT_COLOR, DEFAULT_TEXT_COLOR),
                title_color=self._opt(CONF_TITLE_COLOR, DEFAULT_TITLE_COLOR),
                background=couleur_fond or (0, 0, 0),
            ),
            duration=duree,
            label=" / ".join(messages),
        )

    async def async_show_weather(
        self,
        entite: str | None = None,
        meteo: str | None = None,
        temperature: float | None = None,
        texte: str | None = None,
        duree: float | None = None,
    ) -> None:
        """Pictogramme météo : depuis une entité weather.* ou donné à la main."""
        if entite:
            state = self.hass.states.get(entite)
            if state is None:
                raise ServiceValidationError(
                    translation_domain=DOMAIN,
                    translation_key="invalid_content",
                    translation_placeholders={"error": f"{entite} introuvable"},
                )
            meteo = meteo or render.HA_CONDITION_TO_KIND.get(state.state, "nuageux")
            if temperature is None:
                temperature = state.attributes.get("temperature")
        if meteo is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="invalid_content",
                translation_placeholders={"error": "indique « entite » ou « meteo »"},
            )
        await self._send(
            render.render_weather,
            meteo,
            float(temperature) if temperature is not None else None,
            texte,
            duration=duree,
            label=f"météo {meteo}",
        )

    async def async_clear(self) -> None:
        try:
            await self.backpack.async_clear()
        except BackpackError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="communication_error",
                translation_placeholders={"error": str(err)},
            ) from err
