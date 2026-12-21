"""Ajout du sac : découverte Bluetooth automatique, choix dans la liste ou saisie MAC."""

from __future__ import annotations

import re
from typing import Any

from homeassistant.components.bluetooth import (
    BluetoothServiceInfoBleak,
    async_discovered_service_info,
)
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import CONF_ADDRESS, CONF_NAME
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr, entity_registry as er, selector
import voluptuous as vol

from .const import (
    CONF_DURATION,
    CONF_TEXT_COLOR,
    CONF_TITLE_COLOR,
    DEFAULT_DEVICE_NAME,
    DEFAULT_DURATION,
    DEFAULT_TEXT_COLOR,
    DEFAULT_TITLE_COLOR,
    DOMAIN,
    NAME_PREFIX,
)

_MAC_RE = re.compile(r"^([0-9A-F]{2}:){5}[0-9A-F]{2}$")
_MANUAL_ENTRY = "__manual__"


def _normalize_mac(raw: str) -> str | None:
    """Normalise une adresse MAC en AA:BB:CC:DD:EE:FF, ou None si invalide."""
    cleaned = raw.strip().replace("-", ":").upper()
    if _MAC_RE.fullmatch(cleaned):
        return cleaned
    return None


def _is_backpack(info: BluetoothServiceInfoBleak) -> bool:
    # fff0 est un UUID courant sur les gadgets chinois : on exige aussi le nom « YS… ».
    return (info.name or "").startswith(NAME_PREFIX)


def _title(name: str | None, address: str | None = None) -> str:
    if name and name.strip():
        return f"{DEFAULT_DEVICE_NAME} {name.strip()}"
    if address:
        suffix = address.replace(":", "")[-4:].upper()
        return f"{DEFAULT_DEVICE_NAME} {suffix}"
    return DEFAULT_DEVICE_NAME


@callback
def _move_registry(hass: HomeAssistant, entry: ConfigEntry, old: str, new: str) -> None:
    """Rattache l'appareil et les entités à la nouvelle adresse (noms et historique gardés)."""
    devices = dr.async_get(hass)
    for device in dr.async_entries_for_config_entry(devices, entry.entry_id):
        if (DOMAIN, old) in device.identifiers:
            devices.async_update_device(
                device.id,
                new_identifiers={(DOMAIN, new)},
                new_connections={(dr.CONNECTION_BLUETOOTH, new)},
            )
    entities = er.async_get(hass)
    for entity in er.async_entries_for_config_entry(entities, entry.entry_id):
        if entity.unique_id.startswith(f"{old}_"):
            entities.async_update_entity(
                entity.entity_id, new_unique_id=new + entity.unique_id.removeprefix(old)
            )


class LoyBackpackConfigFlow(ConfigFlow, domain=DOMAIN):
    """Assistant d'ajout."""

    VERSION = 1

    def __init__(self) -> None:
        self._discovery: BluetoothServiceInfoBleak | None = None
        self._found: dict[str, BluetoothServiceInfoBleak] = {}

    async def async_step_bluetooth(
        self, discovery_info: BluetoothServiceInfoBleak
    ) -> ConfigFlowResult:
        await self.async_set_unique_id(discovery_info.address)
        self._abort_if_unique_id_configured()
        if not _is_backpack(discovery_info):
            return self.async_abort(reason="not_supported")
        self._discovery = discovery_info
        self.context["title_placeholders"] = {
            "name": _title(discovery_info.name, discovery_info.address)
        }
        return await self.async_step_bluetooth_confirm()

    async def async_step_bluetooth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        assert self._discovery is not None
        if user_input is not None:
            return self._create_from_info(self._discovery)
        self._set_confirm_only()
        return self.async_show_form(
            step_id="bluetooth_confirm",
            description_placeholders={
                "name": _title(self._discovery.name, self._discovery.address)
            },
        )

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            selected = user_input[CONF_ADDRESS]
            if selected == _MANUAL_ENTRY:
                return await self.async_step_manual()
            info = self._found[selected]
            await self.async_set_unique_id(info.address, raise_on_progress=False)
            self._abort_if_unique_id_configured()
            return self._create_from_info(info)

        self._discover()
        if not self._found:
            return await self.async_step_manual()
        return self.async_show_form(
            step_id="user", data_schema=self._address_schema(include_manual=True)
        )

    async def async_step_manual(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Saisie manuelle de l'adresse MAC Bluetooth (si le sac est éteint ou hors de portée)."""
        errors: dict[str, str] = {}
        if user_input is not None:
            address = _normalize_mac(user_input[CONF_ADDRESS])
            if address is None:
                errors[CONF_ADDRESS] = "invalid_address"
            else:
                await self.async_set_unique_id(address, raise_on_progress=False)
                self._abort_if_unique_id_configured()
                custom_name = (user_input.get(CONF_NAME) or "").strip()
                title = _title(custom_name or None, address)
                return self.async_create_entry(
                    title=title,
                    data={CONF_ADDRESS: address, CONF_NAME: custom_name or title},
                )

        return self.async_show_form(
            step_id="manual",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_ADDRESS): str,
                    vol.Optional(CONF_NAME, default=""): str,
                }
            ),
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Remplacer le sac par un autre, sans perdre entités ni automatisations."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}

        if user_input is not None:
            raw_address = user_input[CONF_ADDRESS]
            info = self._found.get(raw_address)
            if info is not None:
                new_address = info.address
                new_title = _title(info.name, info.address)
                new_name = info.name or new_title
            else:
                normalized = _normalize_mac(raw_address)
                if normalized is None:
                    errors[CONF_ADDRESS] = "invalid_address"
                else:
                    new_address = normalized
                    new_title = _title(None, normalized)
                    new_name = new_title

            if not errors:
                await self.async_set_unique_id(new_address, raise_on_progress=False)
                self._abort_if_unique_id_configured()
                _move_registry(self.hass, entry, entry.data[CONF_ADDRESS], new_address)
                return self.async_update_reload_and_abort(
                    entry,
                    unique_id=new_address,
                    title=new_title,
                    data_updates={CONF_ADDRESS: new_address, CONF_NAME: new_name},
                )

        self._discover()
        schema = (
            self._address_schema(include_manual=False)
            if self._found
            else vol.Schema({vol.Required(CONF_ADDRESS): str})
        )
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=schema,
            errors=errors,
        )

    def _discover(self) -> None:
        """Sacs visibles en Bluetooth et pas encore configurés."""
        current = self._async_current_ids(include_ignore=False)
        self._found = {
            info.address: info
            for info in async_discovered_service_info(self.hass, connectable=True)
            if info.address not in current and _is_backpack(info)
        }

    def _address_schema(self, *, include_manual: bool = False) -> vol.Schema:
        choices = {
            addr: f"{_title(info.name, info.address)} ({addr})"
            for addr, info in self._found.items()
        }
        if include_manual:
            choices[_MANUAL_ENTRY] = "Enter Bluetooth MAC address manually"
        return vol.Schema({vol.Required(CONF_ADDRESS): vol.In(choices)})

    def _create_from_info(self, info: BluetoothServiceInfoBleak) -> ConfigFlowResult:
        title = _title(info.name, info.address)
        return self.async_create_entry(
            title=title,
            data={CONF_ADDRESS: info.address, CONF_NAME: info.name or title},
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return LoyBackpackOptionsFlow()


class LoyBackpackOptionsFlow(OptionsFlow):
    """Réglages : durée d'affichage et couleurs par défaut."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        opts = self.config_entry.options
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_DURATION,
                        default=opts.get(CONF_DURATION, DEFAULT_DURATION),
                    ): selector.NumberSelector(
                        selector.NumberSelectorConfig(
                            min=0,
                            max=3600,
                            step=1,
                            unit_of_measurement="s",
                            mode=selector.NumberSelectorMode.BOX,
                        )
                    ),
                    vol.Required(
                        CONF_TEXT_COLOR,
                        default=opts.get(CONF_TEXT_COLOR, DEFAULT_TEXT_COLOR),
                    ): selector.ColorRGBSelector(),
                    vol.Required(
                        CONF_TITLE_COLOR,
                        default=opts.get(CONF_TITLE_COLOR, DEFAULT_TITLE_COLOR),
                    ): selector.ColorRGBSelector(),
                }
            ),
        )
