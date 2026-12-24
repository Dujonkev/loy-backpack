"""Intégration Home Assistant pour les sacs à dos LED « LOY SPACE »."""

from __future__ import annotations

from pathlib import Path

from homeassistant.components import bluetooth
from homeassistant.components.notify import DOMAIN as NOTIFY_DOMAIN
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_ADDRESS, CONF_NAME, Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv, service
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration
import voluptuous as vol

from . import animation
from .const import (
    ATTR_BACKGROUND,
    ATTR_CAMERA,
    ATTR_COLOR,
    ATTR_DATE,
    ATTR_DIRECTION,
    ATTR_DURATION,
    ATTR_ENTITY,
    ATTR_EVENT,
    ATTR_ICON,
    ATTR_MESSAGES,
    ATTR_PAGE_DURATION,
    ATTR_PATH,
    ATTR_SCROLL,
    ATTR_TEMPERATURE,
    ATTR_TEXT,
    ATTR_TITLE,
    ATTR_WEATHER,
    CARD_URL_PATH,
    CONF_ANIMATION,
    CONF_ANIMATION_ID,
    DOMAIN,
    SERVICE_CLEAR,
    SERVICE_COUNTDOWN,
    SERVICE_ROTATION,
    SERVICE_SHOW_COLOR,
    SERVICE_SHOW_ICON,
    SERVICE_SHOW_IMAGE,
    SERVICE_SHOW_TEXT,
    SERVICE_TURN_SIGNAL,
    SERVICE_WEATHER,
)
from .device import LoyBackpack
from .render import ICON_NAMES, SIGNAL_DIRECTIONS, WEATHER_KINDS

PLATFORMS = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.IMAGE,
    Platform.NOTIFY,
    Platform.SENSOR,
    Platform.SWITCH,
    Platform.TEXT,
]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

type LoyConfigEntry = ConfigEntry[LoyBackpack]

_RGB = vol.All(vol.Coerce(tuple), vol.ExactSequence((cv.byte, cv.byte, cv.byte)))
_DURATION = vol.All(vol.Coerce(float), vol.Range(min=0, max=86400))


async def _async_register_frontend(hass: HomeAssistant) -> None:
    """Enregistre la carte Lovelace embarquée dans le frontend Home Assistant."""
    domain_data = hass.data.setdefault(DOMAIN, {})
    if domain_data.get("frontend_registered") or hass.http is None:
        return
    card_path = Path(__file__).parent / "www" / "loy-backpack-card.js"
    if not card_path.is_file():
        return
    try:
        from homeassistant.components.frontend import add_extra_js_url
        from homeassistant.components.http import StaticPathConfig
    except ImportError:
        return
    await hass.http.async_register_static_paths(
        [StaticPathConfig(CARD_URL_PATH, str(card_path), cache_headers=False)]
    )
    # Sans le frontend (tests, installations minimales), la carte n'a rien à charger.
    if "frontend" in hass.config.components:
        # Le numéro de version force le rechargement de la carte après une mise à jour.
        integration = await async_get_integration(hass, DOMAIN)
        add_extra_js_url(hass, f"{CARD_URL_PATH}?v={integration.version}")
    domain_data["frontend_registered"] = True


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Déclare les actions « afficher_texte », « afficher_image »… sur l'entité notify."""
    await _async_register_frontend(hass)

    service.async_register_platform_entity_service(
        hass,
        DOMAIN,
        SERVICE_SHOW_TEXT,
        entity_domain=NOTIFY_DOMAIN,
        func="async_show_text",
        schema={
            vol.Required(ATTR_TEXT): cv.string,
            vol.Optional(ATTR_TITLE): cv.string,
            vol.Optional(ATTR_COLOR): _RGB,
            vol.Optional(ATTR_BACKGROUND): _RGB,
            vol.Optional(ATTR_DURATION): _DURATION,
            vol.Optional(ATTR_SCROLL): cv.boolean,
        },
    )
    service.async_register_platform_entity_service(
        hass,
        DOMAIN,
        SERVICE_SHOW_IMAGE,
        entity_domain=NOTIFY_DOMAIN,
        func="async_show_image",
        schema={
            vol.Optional(ATTR_PATH): cv.string,
            vol.Optional(ATTR_CAMERA): cv.entity_id,
            vol.Optional(ATTR_DURATION): _DURATION,
        },
    )
    service.async_register_platform_entity_service(
        hass,
        DOMAIN,
        SERVICE_SHOW_COLOR,
        entity_domain=NOTIFY_DOMAIN,
        func="async_show_color",
        schema={
            vol.Required(ATTR_COLOR): _RGB,
            vol.Optional(ATTR_DURATION): _DURATION,
        },
    )
    service.async_register_platform_entity_service(
        hass,
        DOMAIN,
        SERVICE_SHOW_ICON,
        entity_domain=NOTIFY_DOMAIN,
        func="async_show_icon",
        schema={
            vol.Required(ATTR_ICON): vol.In(ICON_NAMES),
            vol.Optional(ATTR_COLOR): _RGB,
            vol.Optional(ATTR_DURATION): _DURATION,
        },
    )
    service.async_register_platform_entity_service(
        hass,
        DOMAIN,
        SERVICE_CLEAR,
        entity_domain=NOTIFY_DOMAIN,
        func="async_clear",
        schema=None,
    )
    service.async_register_platform_entity_service(
        hass,
        DOMAIN,
        SERVICE_TURN_SIGNAL,
        entity_domain=NOTIFY_DOMAIN,
        func="async_turn_signal",
        schema={
            vol.Required(ATTR_DIRECTION): vol.In(SIGNAL_DIRECTIONS),
            vol.Optional(ATTR_COLOR): _RGB,
            vol.Optional(ATTR_DURATION): _DURATION,
        },
    )
    service.async_register_platform_entity_service(
        hass,
        DOMAIN,
        SERVICE_ROTATION,
        entity_domain=NOTIFY_DOMAIN,
        func="async_show_rotation",
        schema={
            vol.Required(ATTR_MESSAGES): vol.All(
                cv.ensure_list, [cv.string], vol.Length(min=1, max=20)
            ),
            vol.Optional(ATTR_PAGE_DURATION, default=4): vol.All(
                vol.Coerce(float), vol.Range(min=1, max=60)
            ),
            vol.Optional(ATTR_COLOR): _RGB,
            vol.Optional(ATTR_BACKGROUND): _RGB,
            vol.Optional(ATTR_DURATION): _DURATION,
        },
    )
    service.async_register_platform_entity_service(
        hass,
        DOMAIN,
        SERVICE_WEATHER,
        entity_domain=NOTIFY_DOMAIN,
        func="async_show_weather",
        schema={
            vol.Optional(ATTR_ENTITY): cv.entity_id,
            vol.Optional(ATTR_WEATHER): vol.In(WEATHER_KINDS),
            vol.Optional(ATTR_TEMPERATURE): vol.Coerce(float),
            vol.Optional(ATTR_TEXT): cv.string,
            vol.Optional(ATTR_DURATION): _DURATION,
        },
    )
    service.async_register_platform_entity_service(
        hass,
        DOMAIN,
        SERVICE_COUNTDOWN,
        entity_domain=NOTIFY_DOMAIN,
        func="async_show_countdown",
        schema={
            vol.Required(ATTR_DATE): cv.date,
            vol.Required(ATTR_EVENT): vol.All(cv.string, vol.Length(min=1, max=60)),
            vol.Optional(ATTR_COLOR): _RGB,
            vol.Optional(ATTR_DURATION): _DURATION,
        },
    )
    return True


def _animation_choice(entry: ConfigEntry) -> tuple[str | None, str | None]:
    return entry.options.get(CONF_ANIMATION), entry.options.get(CONF_ANIMATION_ID)


async def async_setup_entry(hass: HomeAssistant, entry: LoyConfigEntry) -> bool:
    address: str = entry.data[CONF_ADDRESS]
    name: str = entry.data.get(CONF_NAME) or entry.title

    # Le sac peut être éteint au démarrage de HA : on résout le BLEDevice à la demande
    # via le gestionnaire Bluetooth afin de toujours passer par le meilleur adaptateur / proxy.
    backpack = LoyBackpack(
        hass,
        address=address,
        name=name,
        ble_device_callback=lambda: bluetooth.async_ble_device_from_address(
            hass, address, connectable=True
        ),
    )
    if last_info := bluetooth.async_last_service_info(hass, address, connectable=True):
        backpack.update_advertisement(last_info)

    backpack.default_gif = await animation.async_load(hass, entry)
    entry.runtime_data = backpack
    # Pas encore vu : traité comme un sac éteint, pour lui remettre son animation à l'allumage.
    gone = True

    @callback
    def _seen(
        info: bluetooth.BluetoothServiceInfoBleak, _change: bluetooth.BluetoothChange
    ) -> None:
        nonlocal gone
        backpack.update_advertisement(info)
        # Une annonce rejouée au démarrage ne prouve pas que le sac est là.
        if gone and bluetooth.async_address_present(hass, address, connectable=True):
            # Rallumé ou revenu à portée : il montre sa propre animation, on remet la bonne.
            gone = False
            if backpack.revert_failed or (
                backpack.default_gif is not None and backpack.last_message is None
            ):
                entry.async_create_background_task(
                    hass, backpack.async_try_default(), "loy_backpack animation"
                )

    @callback
    def _lost(_info: bluetooth.BluetoothServiceInfoBleak) -> None:
        nonlocal gone
        gone = True

    entry.async_on_unload(bluetooth.async_track_unavailable(hass, _lost, address, connectable=True))

    chosen = _animation_choice(entry)

    async def _options_updated(hass: HomeAssistant, entry: LoyConfigEntry) -> None:
        """Affiche tout de suite la nouvelle animation choisie."""
        nonlocal chosen
        if (choice := _animation_choice(entry)) == chosen:
            return
        chosen = choice
        backpack.default_gif = await animation.async_load(hass, entry)
        entry.async_create_background_task(
            hass, backpack.async_try_default(), "loy_backpack animation"
        )

    entry.async_on_unload(entry.add_update_listener(_options_updated))

    entry.async_on_unload(
        bluetooth.async_register_callback(
            hass,
            _seen,
            bluetooth.BluetoothCallbackMatcher(address=address, connectable=True),
            bluetooth.BluetoothScanningMode.PASSIVE,
        )
    )

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: LoyConfigEntry) -> bool:
    if unload_ok := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        await entry.runtime_data.async_shutdown()
    return unload_ok


async def async_remove_entry(hass: HomeAssistant, entry: LoyConfigEntry) -> None:
    """Efface l'image choisie."""
    await animation.async_remove(hass, entry.entry_id)
