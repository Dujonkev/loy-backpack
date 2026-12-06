"""Tests : config flow, entités, envoi d'une notification (BLE simulé)."""

from unittest.mock import AsyncMock, patch

from homeassistant import config_entries
from homeassistant.components.bluetooth import BluetoothServiceInfoBleak
from homeassistant.const import CONF_ADDRESS, CONF_NAME
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.loy_backpack import protocol
from custom_components.loy_backpack.const import DOMAIN

ADDR = "AA:BB:CC:DD:EE:FF"


def _info():
    from bleak.backends.device import BLEDevice
    from bleak.backends.scanner import AdvertisementData
    adv = AdvertisementData(
        local_name="YS5257111003", manufacturer_data={}, service_data={},
        service_uuids=[], tx_power=None, rssi=-60, platform_data=(),
    )
    return BluetoothServiceInfoBleak(
        name="YS5257111003", address=ADDR, rssi=-60, manufacturer_data={},
        service_data={}, service_uuids=[], source="local",
        device=BLEDevice(ADDR, "YS5257111003", None), advertisement=adv,
        connectable=True, time=0, tx_power=None,
    )


async def test_bluetooth_discovery(hass):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_BLUETOOTH}, data=_info()
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "bluetooth_confirm"
    with patch("custom_components.loy_backpack.async_setup_entry", return_value=True):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {CONF_ADDRESS: ADDR, CONF_NAME: "YS5257111003"}
    assert result["title"] == "Sac LED YS5257111003"


async def test_user_no_device(hass):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "no_devices_found"


class FakeClient:
    def __init__(self):
        self.is_connected = True
        self.writes = []
        self._cb = None

    async def start_notify(self, uuid, cb):
        self._cb = cb

    async def write_gatt_char(self, uuid, data, response=False):
        self.writes.append(bytes(data))
        # ACK OK immédiat
        self._cb(None, bytearray(bytes.fromhex("aa55ffff07000000818200") + b"\0\0"))

    async def disconnect(self):
        self.is_connected = False


async def test_setup_and_notify(hass):
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id=ADDR, title="Sac LED YS1",
        data={CONF_ADDRESS: ADDR, CONF_NAME: "YS1"}, options={"duree": 0},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    reg = er.async_get(hass)
    ents = {e.entity_id for e in er.async_entries_for_config_entry(reg, entry.entry_id)}
    print(ents)
    notify_id = next(e for e in ents if e.startswith("notify."))
    assert any(e.startswith("button.") for e in ents)
    assert any(e.startswith("binary_sensor.") for e in ents)

    client = FakeClient()
    with patch(
        "custom_components.loy_backpack.device.establish_connection",
        AsyncMock(return_value=client),
    ):
        await hass.services.async_call(
            "notify", "send_message",
            {"entity_id": notify_id, "title": "Cosmo Sushi", "message": "Commande prête à récupérer"},
            blocking=True,
        )
        assert client.writes[0] == protocol.READY
        assert client.writes[-1] == protocol.FINALIZE
        assert len(client.writes) >= 3
        n = len(client.writes)
        await hass.services.async_call(
            DOMAIN, "afficher_texte",
            {"entity_id": notify_id, "texte": "Le scooter Steed-e est à 12 % de batterie, pense à le recharger", "couleur": [255, 0, 0]},
            blocking=True,
        )
        assert len(client.writes) - n >= 4  # texte long = pages (GIF léger)
        await hass.services.async_call(DOMAIN, "afficher_couleur",
            {"entity_id": notify_id, "couleur": [0, 255, 0]}, blocking=True)
        button = next(e for e in ents if e.startswith("button."))
        await hass.services.async_call("button", "press", {"entity_id": button}, blocking=True)
        assert client.writes[-1] == protocol.CLEAR

        # Entité texte : le message tapé s'affiche, vide = animation d'origine.
        text_id = next(e for e in ents if e.startswith("text."))
        n = len(client.writes)
        await hass.services.async_call(
            "text", "set_value", {"entity_id": text_id, "value": "Bonjour"}, blocking=True
        )
        assert client.writes[n] == protocol.READY
        assert hass.states.get(text_id).state == "Bonjour"
        await hass.services.async_call(
            "text", "set_value", {"entity_id": text_id, "value": ""}, blocking=True
        )
        assert client.writes[-1] == protocol.CLEAR
        assert hass.states.get(text_id).state == ""

        from custom_components.loy_backpack.diagnostics import (
            async_get_config_entry_diagnostics,
        )

        diag = await async_get_config_entry_diagnostics(hass, entry)
        assert ADDR not in str(diag)
    state = hass.states.get(notify_id)
    print(state)
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_user_picks_detected_backpack(hass):
    with patch(
        "custom_components.loy_backpack.config_flow.async_discovered_service_info",
        return_value=[_info()],
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}
        )
    assert result["step_id"] == "user"
    with patch("custom_components.loy_backpack.async_setup_entry", return_value=True):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_ADDRESS: ADDR}
        )
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_options(hass):
    entry = MockConfigEntry(domain=DOMAIN, unique_id=ADDR, data={CONF_ADDRESS: ADDR})
    entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {"duree": 10, "couleur_texte": [0, 255, 0], "couleur_titre": [255, 0, 0]},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options["duree"] == 10


async def test_errors_are_translated(hass):
    """Sac injoignable et chemin d'image interdit : erreurs claires et traduites."""
    import pytest
    from bleak.exc import BleakError
    from homeassistant.exceptions import HomeAssistantError, ServiceValidationError

    entry = MockConfigEntry(
        domain=DOMAIN, unique_id=ADDR, title="Sac LED YS1",
        data={CONF_ADDRESS: ADDR, CONF_NAME: "YS1"},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    ents = {e.entity_id for e in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)}
    notify_id = next(e for e in ents if e.startswith("notify."))

    with (
        patch(
            "custom_components.loy_backpack.device.establish_connection",
            AsyncMock(side_effect=BleakError("hors de portée")),
        ),
        pytest.raises(HomeAssistantError) as err,
    ):
        await hass.services.async_call(
            "notify", "send_message", {"entity_id": notify_id, "message": "Salut"}, blocking=True
        )
    assert err.value.translation_key == "communication_error"

    with pytest.raises(ServiceValidationError) as err:
        await hass.services.async_call(
            DOMAIN, "afficher_image", {"entity_id": notify_id, "chemin": "/etc/passwd"}, blocking=True
        )
    assert err.value.translation_key == "path_not_allowed"
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_message_restored_after_restart(hass):
    """Le dernier message affiché est restauré au démarrage de Home Assistant."""
    from homeassistant.core import State
    from pytest_homeassistant_custom_component.common import mock_restore_cache

    er.async_get(hass).async_get_or_create(
        "text", DOMAIN, f"{ADDR}_message", suggested_object_id="sac_led_message"
    )
    mock_restore_cache(hass, [State("text.sac_led_message", "Livraison en cours")])
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id=ADDR, title="Sac LED YS1",
        data={CONF_ADDRESS: ADDR, CONF_NAME: "YS1"},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get("text.sac_led_message").state == "Livraison en cours"
    assert entry.runtime_data.last_message == "Livraison en cours"
    assert await hass.config_entries.async_unload(entry.entry_id)
