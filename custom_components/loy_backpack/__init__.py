"""Intégration Home Assistant pour les sacs à dos LED « LOY SPACE »."""

from __future__ import annotations

import voluptuous as vol
from bleak.backends.device import BLEDevice
from homeassistant.components import bluetooth
from homeassistant.components.notify import DOMAIN as NOTIFY_DOMAIN
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_ADDRESS, CONF_NAME, Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import service
from homeassistant.helpers.typing import ConfigType

from .const import (
    ATTR_BACKGROUND,
    ATTR_COLOR,
    ATTR_DIRECTION,
    ATTR_DURATION,
    ATTR_ENTITY,
    ATTR_MESSAGES,
    ATTR_PAGE_DURATION,
    ATTR_PATH,
    ATTR_SCROLL,
    ATTR_TEMPERATURE,
    ATTR_TEXT,
    ATTR_TITLE,
    ATTR_WEATHER,
    DOMAIN,
    SERVICE_CLEAR,
    SERVICE_ROTATION,
    SERVICE_SHOW_COLOR,
    SERVICE_SHOW_IMAGE,
    SERVICE_SHOW_TEXT,
    SERVICE_TURN_SIGNAL,
    SERVICE_WEATHER,
)
from .device import LoyBackpack
from .render import SIGNAL_DIRECTIONS, WEATHER_KINDS

PLATFORMS = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.NOTIFY,
    Platform.SWITCH,
    Platform.TEXT,
]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

type LoyConfigEntry = ConfigEntry[LoyBackpack]

_RGB = vol.All(vol.Coerce(tuple), vol.ExactSequence((cv.byte, cv.byte, cv.byte)))
_DURATION = vol.All(vol.Coerce(float), vol.Range(min=0, max=86400))


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Déclare les actions « afficher_texte », « afficher_image »… sur l'entité notify."""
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
            vol.Required(ATTR_PATH): cv.string,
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
            vol.Required(ATTR_MESSAGES): vol.All(cv.ensure_list, [cv.string], vol.Length(min=1, max=20)),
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
    return True


async def async_setup_entry(hass: HomeAssistant, entry: LoyConfigEntry) -> bool:
    address: str = entry.data[CONF_ADDRESS]
    name: str = entry.data.get(CONF_NAME) or entry.title

    # Le sac peut être éteint au démarrage de HA : on démarre quand même,
    # la connexion passera par le meilleur adaptateur / proxy qui le voit.
    ble_device = bluetooth.async_ble_device_from_address(
        hass, address, connectable=True
    ) or BLEDevice(address, name, None)
    backpack = LoyBackpack(hass, ble_device, name)
    entry.runtime_data = backpack

    @callback
    def _seen(
        info: bluetooth.BluetoothServiceInfoBleak, _change: bluetooth.BluetoothChange
    ) -> None:
        backpack.set_ble_device(info.device)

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
