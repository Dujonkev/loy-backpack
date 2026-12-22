"""Tests : config flow, entités, envoi d'une notification (BLE simulé)."""

from __future__ import annotations

from io import BytesIO
from unittest.mock import AsyncMock, patch

from bleak.exc import BleakError
from homeassistant import config_entries
from homeassistant.components.bluetooth import BluetoothServiceInfoBleak
from homeassistant.components.camera import Image as CameraImage
from homeassistant.const import CONF_ADDRESS, CONF_NAME, EntityCategory
from homeassistant.core import State
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import device_registry as dr, entity_registry as er
from PIL import Image
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, mock_restore_cache

from custom_components.loy_backpack import protocol
from custom_components.loy_backpack.const import DOMAIN

ADDR = "AA:BB:CC:DD:EE:FF"


def _info():
    from bleak.backends.device import BLEDevice
    from bleak.backends.scanner import AdvertisementData

    adv = AdvertisementData(
        local_name="YS5257111003",
        manufacturer_data={},
        service_data={},
        service_uuids=[],
        tx_power=None,
        rssi=-60,
        platform_data=(),
    )
    return BluetoothServiceInfoBleak(
        name="YS5257111003",
        address=ADDR,
        rssi=-60,
        manufacturer_data={},
        service_data={},
        service_uuids=[],
        source="local",
        device=BLEDevice(ADDR, "YS5257111003", None),
        advertisement=adv,
        connectable=True,
        time=0,
        tx_power=None,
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
    assert result["title"] == "LOY Backpack YS5257111003"


async def test_user_manual_entry_fallback(hass):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "manual"

    # Invalid MAC address
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_ADDRESS: "not-a-mac"}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {CONF_ADDRESS: "invalid_address"}

    # Valid MAC address (normalized to uppercase colons)
    with patch("custom_components.loy_backpack.async_setup_entry", return_value=True):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_ADDRESS: "aa-bb-cc-dd-ee-ff", CONF_NAME: ""}
        )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {CONF_ADDRESS: ADDR, CONF_NAME: "LOY Backpack EEFF"}
    assert result["title"] == "LOY Backpack EEFF"


class FakeClient:
    def __init__(self, *, fail_start_notify: bool = False):
        self.is_connected = True
        self.writes: list[bytes] = []
        self.disconnected_count = 0
        self._cb = None
        self._fail_start_notify = fail_start_notify

    async def start_notify(self, uuid, cb):
        if self._fail_start_notify:
            raise BleakError("notify failed")
        self._cb = cb

    async def write_gatt_char(self, uuid, data, response=False):
        self.writes.append(bytes(data))
        # Le sac répète la commande finale au lieu de l'acquitter.
        if bytes(data) == protocol.FINALIZE:
            self._cb(None, bytearray(data))
            return
        # ACK OK immédiat
        self._cb(None, bytearray(bytes.fromhex("aa55ffff07000000818200") + b"\0\0"))

    async def disconnect(self):
        self.is_connected = False
        self.disconnected_count += 1


async def test_setup_and_notify(hass):
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=ADDR,
        title="LOY Backpack YS1",
        data={CONF_ADDRESS: ADDR, CONF_NAME: "YS1"},
        options={"duree": 0},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    reg = er.async_get(hass)
    ent_entries = er.async_entries_for_config_entry(reg, entry.entry_id)
    ents = {e.entity_id for e in ent_entries}
    notify_id = next(e for e in ents if e.startswith("notify."))
    assert any(e.startswith("button.") for e in ents)
    assert any(e.startswith("binary_sensor.") for e in ents)
    assert any(e.startswith("image.") for e in ents)
    sensor_entries = [e for e in ent_entries if e.domain == "sensor"]
    assert {e.unique_id for e in sensor_entries} == {
        f"{ADDR}_rssi",
        f"{ADDR}_last_seen",
        f"{ADDR}_last_transfer_duration",
    }
    assert all(e.entity_category is EntityCategory.DIAGNOSTIC for e in sensor_entries)
    presence_entry = next(e for e in ent_entries if e.domain == "binary_sensor")
    assert presence_entry.entity_category is EntityCategory.DIAGNOSTIC

    client = FakeClient()
    with (
        patch(
            "custom_components.loy_backpack.bluetooth.async_ble_device_from_address",
            return_value=_info().device,
        ),
        patch(
            "custom_components.loy_backpack.device.establish_connection",
            AsyncMock(return_value=client),
        ),
    ):
        await hass.services.async_call(
            "notify",
            "send_message",
            {"entity_id": notify_id, "title": "Livraison", "message": "Commande prête à récupérer"},
            blocking=True,
        )
        assert client.writes[0] == protocol.READY
        assert client.writes[-1] == protocol.FINALIZE
        assert len(client.writes) >= 3
        assert entry.runtime_data.last_gif is not None
        assert entry.runtime_data.last_transfer_duration is not None

        n = len(client.writes)
        await hass.services.async_call(
            DOMAIN,
            "afficher_texte",
            {
                "entity_id": notify_id,
                "texte": "La batterie est à 12 %, pense à la recharger bientôt",
                "couleur": [255, 0, 0],
            },
            blocking=True,
        )
        assert len(client.writes) - n >= 4  # texte long = pages (GIF léger)
        await hass.services.async_call(
            DOMAIN,
            "afficher_couleur",
            {"entity_id": notify_id, "couleur": [0, 255, 0]},
            blocking=True,
        )
        await hass.services.async_call(
            DOMAIN,
            "afficher_icone",
            {"entity_id": notify_id, "icone": "heart"},
            blocking=True,
        )
        assert hass.states.get(notify_id).attributes["message_affiche"] == "icône heart"

        # Camera snapshot support in afficher_image
        buf = BytesIO()
        Image.new("RGB", (80, 60), (0, 128, 255)).save(buf, format="JPEG")
        with patch(
            "custom_components.loy_backpack.notify.camera.async_get_image",
            AsyncMock(return_value=CameraImage("image/jpeg", buf.getvalue())),
        ):
            await hass.services.async_call(
                DOMAIN,
                "afficher_image",
                {"entity_id": notify_id, "camera_entity_id": "camera.front_door"},
                blocking=True,
            )
            assert hass.states.get(notify_id).attributes["message_affiche"] == "camera.front_door"

        button = next(e.entity_id for e in ent_entries if e.unique_id.endswith("effacer"))
        await hass.services.async_call("button", "press", {"entity_id": button}, blocking=True)
        assert client.writes[-1] == protocol.CLEAR
        assert entry.runtime_data.last_gif is None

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

        # >255 char last_message does not crash LoyMessageText
        entry.runtime_data.last_message = "A" * 400
        entry.runtime_data._notify_listeners()
        assert len(hass.states.get(text_id).state) == 255

        from custom_components.loy_backpack.diagnostics import (
            async_get_config_entry_diagnostics,
        )

        diag = await async_get_config_entry_diagnostics(hass, entry)
        assert ADDR not in str(diag)
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_start_notify_failure_disconnects_client(hass):
    """If start_notify fails, client.disconnect() must be called to avoid leaking the BLE slot."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=ADDR,
        title="LOY Backpack YS1",
        data={CONF_ADDRESS: ADDR, CONF_NAME: "YS1"},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    notify_id = next(
        e.entity_id
        for e in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
        if e.domain == "notify"
    )
    failing_client = FakeClient(fail_start_notify=True)
    with (
        patch(
            "custom_components.loy_backpack.bluetooth.async_ble_device_from_address",
            return_value=_info().device,
        ),
        patch(
            "custom_components.loy_backpack.device.establish_connection",
            AsyncMock(return_value=failing_client),
        ),
        pytest.raises(HomeAssistantError) as err,
    ):
        await hass.services.async_call(
            "notify", "send_message", {"entity_id": notify_id, "message": "Hi"}, blocking=True
        )
    assert err.value.translation_key == "communication_error"
    assert failing_client.disconnected_count >= 2  # disconnected on each attempt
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
    """Sac hors de portée, erreur BLE, chemin interdit, météo invalide : erreurs traduites."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=ADDR,
        title="LOY Backpack YS1",
        data={CONF_ADDRESS: ADDR, CONF_NAME: "YS1"},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    ents = {
        e.entity_id for e in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    }
    notify_id = next(e for e in ents if e.startswith("notify."))

    # Out of range (no BLEDevice)
    with pytest.raises(HomeAssistantError) as err:
        await hass.services.async_call(
            "notify", "send_message", {"entity_id": notify_id, "message": "Salut"}, blocking=True
        )
    assert err.value.translation_key == "out_of_range"

    # BLE communication error when device is visible
    with (
        patch(
            "custom_components.loy_backpack.bluetooth.async_ble_device_from_address",
            return_value=_info().device,
        ),
        patch(
            "custom_components.loy_backpack.device.establish_connection",
            AsyncMock(side_effect=BleakError("connection failed")),
        ),
        pytest.raises(HomeAssistantError) as err,
    ):
        await hass.services.async_call(
            "notify", "send_message", {"entity_id": notify_id, "message": "Salut"}, blocking=True
        )
    assert err.value.translation_key == "communication_error"

    with pytest.raises(ServiceValidationError) as err:
        await hass.services.async_call(
            DOMAIN,
            "afficher_image",
            {"entity_id": notify_id, "chemin": "/etc/passwd"},
            blocking=True,
        )
    assert err.value.translation_key == "path_not_allowed"

    with pytest.raises(ServiceValidationError) as err:
        await hass.services.async_call(
            DOMAIN, "afficher_image", {"entity_id": notify_id}, blocking=True
        )
    assert err.value.translation_key == "image_source_required"

    hass.states.async_set("weather.broken", "sunny", {"temperature": "not-a-number"})
    with pytest.raises(ServiceValidationError) as err:
        await hass.services.async_call(
            DOMAIN,
            "afficher_meteo",
            {"entity_id": notify_id, "entite": "weather.broken"},
            blocking=True,
        )
    assert err.value.translation_key == "invalid_temperature"
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_message_restored_after_restart(hass):
    """Le dernier message affiché est restauré au démarrage de Home Assistant."""
    er.async_get(hass).async_get_or_create(
        "text", DOMAIN, f"{ADDR}_message", suggested_object_id="sac_led_message"
    )
    mock_restore_cache(hass, [State("text.sac_led_message", "Livraison en cours")])
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=ADDR,
        title="LOY Backpack YS1",
        data={CONF_ADDRESS: ADDR, CONF_NAME: "YS1"},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get("text.sac_led_message").state == "Livraison en cours"
    assert entry.runtime_data.last_message == "Livraison en cours"
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_turn_signal_and_rotation(hass):
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=ADDR,
        title="LOY Backpack YS1",
        data={CONF_ADDRESS: ADDR, CONF_NAME: "YS1"},
        options={"duree": 0},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    reg = er.async_get(hass)
    entries = er.async_entries_for_config_entry(reg, entry.entry_id)
    notify_id = next(e.entity_id for e in entries if e.domain == "notify")
    signal_buttons = {
        e.unique_id.rsplit("_", 1)[-1]: e.entity_id
        for e in entries
        if e.domain == "button" and "clignotant" in e.unique_id
    }
    assert set(signal_buttons) == {"gauche", "droite", "detresse"}

    client = FakeClient()
    with (
        patch(
            "custom_components.loy_backpack.bluetooth.async_ble_device_from_address",
            return_value=_info().device,
        ),
        patch(
            "custom_components.loy_backpack.device.establish_connection",
            AsyncMock(return_value=client),
        ),
    ):
        await hass.services.async_call(
            "button", "press", {"entity_id": signal_buttons["gauche"]}, blocking=True
        )
        assert client.writes[0] == protocol.READY
        assert client.writes[-1] == protocol.FINALIZE
        state = hass.states.get(notify_id)
        assert state.attributes["message_affiche"] == "clignotant gauche"

        await hass.services.async_call(
            DOMAIN,
            "clignotant",
            {"entity_id": notify_id, "direction": "detresse", "duree": 0},
            blocking=True,
        )
        assert hass.states.get(notify_id).attributes["message_affiche"] == "clignotant detresse"

        await hass.services.async_call(
            DOMAIN,
            "afficher_rotation",
            {
                "entity_id": notify_id,
                "messages": ["Bus 7 | dans 4 min", "20:55"],
                "duree_page": 3,
            },
            blocking=True,
        )
        assert (
            hass.states.get(notify_id).attributes["message_affiche"] == "Bus 7 | dans 4 min / 20:55"
        )

        with pytest.raises(ServiceValidationError):
            await hass.services.async_call(
                DOMAIN,
                "afficher_rotation",
                {"entity_id": notify_id, "messages": ["x" * 200]},
                blocking=True,
            )
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_delivery_mode_and_weather(hass):
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=ADDR,
        title="LOY Backpack YS1",
        data={CONF_ADDRESS: ADDR, CONF_NAME: "YS1"},
        options={"duree": 0},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    entries = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    notify_id = next(e.entity_id for e in entries if e.domain == "notify")
    switch_id = next(e.entity_id for e in entries if e.domain == "switch")
    hass.states.async_set("weather.home", "rainy", {"temperature": 12.4})

    client = FakeClient()
    with (
        patch(
            "custom_components.loy_backpack.bluetooth.async_ble_device_from_address",
            return_value=_info().device,
        ),
        patch(
            "custom_components.loy_backpack.device.establish_connection",
            AsyncMock(return_value=client),
        ),
    ):
        await hass.services.async_call("switch", "turn_on", {"entity_id": switch_id}, blocking=True)
        assert hass.states.get(switch_id).state == "on"
        assert hass.states.get(notify_id).attributes["message_affiche"] == "mode livraison"
        await hass.services.async_call(
            "switch", "turn_off", {"entity_id": switch_id}, blocking=True
        )
        assert hass.states.get(switch_id).state == "off"
        assert client.writes[-1] == protocol.CLEAR

        await hass.services.async_call(
            DOMAIN,
            "afficher_meteo",
            {"entity_id": notify_id, "entite": "weather.home", "texte": "Maison"},
            blocking=True,
        )
        assert hass.states.get(notify_id).attributes["message_affiche"] == "météo pluie"
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_reconfigure_replaces_backpack(hass):
    """Le nouveau sac reprend l'appareil et les identifiants d'entités de l'ancien."""
    old = "11:22:33:44:55:66"
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=old,
        title="LOY Backpack YS1",
        data={CONF_ADDRESS: old, CONF_NAME: "YS1"},
        options={"duree": 0},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    reg = er.async_get(hass)
    before = {e.entity_id for e in er.async_entries_for_config_entry(reg, entry.entry_id)}

    with patch(
        "custom_components.loy_backpack.config_flow.async_discovered_service_info",
        return_value=[_info()],
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": config_entries.SOURCE_RECONFIGURE, "entry_id": entry.entry_id},
        )
        assert result["step_id"] == "reconfigure"
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_ADDRESS: ADDR}
        )
    await hass.async_block_till_done()

    assert result["reason"] == "reconfigure_successful"
    assert entry.unique_id == entry.data[CONF_ADDRESS] == ADDR
    assert entry.state is config_entries.ConfigEntryState.LOADED
    entities = er.async_entries_for_config_entry(reg, entry.entry_id)
    assert {e.entity_id for e in entities} == before
    assert all(e.unique_id.startswith(ADDR) for e in entities)
    assert len(dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)) == 1


async def test_device_race_conditions_and_delivery_guards(hass):
    """Verify disconnect identity check, failed clear preserves revert, and delivery switch guards."""
    from datetime import UTC, datetime

    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=ADDR,
        title="LOY Backpack YS1",
        data={CONF_ADDRESS: ADDR, CONF_NAME: "YS1"},
        options={"duree": 60},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    backpack = entry.runtime_data

    # 1. _on_disconnected with stale client does not clear active client
    active_client = FakeClient()
    stale_client = FakeClient()
    backpack._client = active_client
    backpack._on_disconnected(stale_client)
    assert backpack._client is active_client
    backpack._on_disconnected(active_client)
    assert backpack._client is None

    # 2. Failed async_clear() does NOT cancel active _revert_cancel
    backpack._set_revert(60)
    assert backpack.has_active_revert is True
    with pytest.raises(HomeAssistantError):
        notify_id = next(
            e.entity_id
            for e in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
            if e.domain == "notify"
        )
        await hass.services.async_call(DOMAIN, "effacer", {"entity_id": notify_id}, blocking=True)
    assert backpack.has_active_revert is True

    # 3. Delivery switch periodic tick skips when has_active_revert or out of range
    from custom_components.loy_backpack.switch import LoyDeliverySwitch

    switch_entity = LoyDeliverySwitch(backpack, "mode_livraison")
    switch_entity.hass = hass
    send_mock = AsyncMock()
    with patch.object(backpack, "async_send_gif", send_mock):
        # Active revert -> skipped
        await switch_entity._push(_now=datetime.now(UTC))
        assert send_mock.call_count == 0

        # Clear revert, still out of range -> skipped
        backpack._set_revert(0)
        with patch(
            "custom_components.loy_backpack.switch.bluetooth.async_address_present",
            return_value=False,
        ):
            await switch_entity._push(_now=datetime.now(UTC))
            assert send_mock.call_count == 0

    assert await hass.config_entries.async_unload(entry.entry_id)
