"""Ajout du sac : découverte Bluetooth automatique ou choix dans la liste."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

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
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import (
    CONF_DURATION,
    CONF_TEXT_COLOR,
    CONF_TITLE_COLOR,
    DEFAULT_DURATION,
    DEFAULT_TEXT_COLOR,
    DEFAULT_TITLE_COLOR,
    DOMAIN,
    NAME_PREFIX,
)


def _is_backpack(info: BluetoothServiceInfoBleak) -> bool:
    # fff0 est un UUID courant sur les gadgets chinois : on exige aussi le nom « YS… ».
    return (info.name or "").startswith(NAME_PREFIX)


def _title(info: BluetoothServiceInfoBleak) -> str:
    return f"Sac LED {info.name}" if info.name else "Sac LED"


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
        self.context["title_placeholders"] = {"name": _title(discovery_info)}
        return await self.async_step_bluetooth_confirm()

    async def async_step_bluetooth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        assert self._discovery is not None
        if user_input is not None:
            return self._create(self._discovery)
        self._set_confirm_only()
        return self.async_show_form(
            step_id="bluetooth_confirm",
            description_placeholders={"name": _title(self._discovery)},
        )

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            info = self._found[user_input[CONF_ADDRESS]]
            await self.async_set_unique_id(info.address, raise_on_progress=False)
            self._abort_if_unique_id_configured()
            return self._create(info)

        current = self._async_current_ids(include_ignore=False)
        self._found = {
            info.address: info
            for info in async_discovered_service_info(self.hass, connectable=True)
            if info.address not in current and _is_backpack(info)
        }
        if not self._found:
            return self.async_abort(reason="no_devices_found")
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_ADDRESS): vol.In(
                        {
                            addr: f"{_title(info)} ({addr})"
                            for addr, info in self._found.items()
                        }
                    )
                }
            ),
        )

    def _create(self, info: BluetoothServiceInfoBleak) -> ConfigFlowResult:
        return self.async_create_entry(
            title=_title(info),
            data={CONF_ADDRESS: info.address, CONF_NAME: info.name or "Sac LED"},
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return LoyBackpackOptionsFlow()


class LoyBackpackOptionsFlow(OptionsFlow):
    """Réglages : durée d'affichage et couleurs par défaut."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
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
