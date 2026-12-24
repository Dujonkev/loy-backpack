"""Animation par défaut : celle que le sac reprend après chaque message."""

from __future__ import annotations

from base64 import b64decode, b64encode
import binascii
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from . import render
from .const import ANIMATION_FILE, ANIMATION_ORIGINAL, CONF_ANIMATION, DOMAIN

_LOGGER = logging.getLogger(__name__)


def _store(hass: HomeAssistant, entry_id: str) -> Store[dict[str, str]]:
    return Store(hass, 1, f"{DOMAIN}.{entry_id}.animation")


async def async_save(hass: HomeAssistant, entry_id: str, gif: bytes) -> None:
    """Garde l'image choisie, déjà convertie pour l'écran."""
    await _store(hass, entry_id).async_save({"gif": b64encode(gif).decode()})


async def async_saved(hass: HomeAssistant, entry_id: str) -> bytes | None:
    """Image choisie, ou None s'il n'y en a pas."""
    data = await _store(hass, entry_id).async_load()
    if not data:
        return None
    try:
        return b64decode(data["gif"], validate=True) or None
    except (KeyError, TypeError, binascii.Error):
        return None


async def async_remove(hass: HomeAssistant, entry_id: str) -> None:
    """Efface l'image choisie."""
    await _store(hass, entry_id).async_remove()


async def async_load(hass: HomeAssistant, entry: ConfigEntry) -> bytes | None:
    """GIF à remettre après un message, ou None pour l'animation enregistrée dans le sac."""
    choice = entry.options.get(CONF_ANIMATION, ANIMATION_ORIGINAL)
    if choice == ANIMATION_ORIGINAL:
        return None
    if choice == ANIMATION_FILE:
        gif = await async_saved(hass, entry.entry_id)
        if gif is None:
            _LOGGER.warning("Image par défaut introuvable : retour à l'animation du sac")
        return gif
    if choice in render.ICON_NAMES:
        return await hass.async_add_executor_job(render.render_icon, choice)
    return None
