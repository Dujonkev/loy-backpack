"""Animation par défaut choisie dans les réglages."""

from __future__ import annotations

from contextlib import contextmanager
from datetime import timedelta
from io import BytesIO
from pathlib import Path
from unittest.mock import AsyncMock, patch

from homeassistant.const import CONF_ADDRESS
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.util import dt as dt_util
from PIL import Image
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.loy_backpack import protocol, render
from custom_components.loy_backpack.const import DOMAIN
from custom_components.loy_backpack.device import BackpackError

from .test_integration import ADDR, FakeClient, _info

BASE = {"duree": 30, "couleur_texte": [255, 255, 255], "couleur_titre": [255, 200, 0]}


@pytest.fixture
def client():
    fake = FakeClient()
    module = "custom_components.loy_backpack"
    with (
        patch(f"{module}.bluetooth.async_ble_device_from_address", return_value=_info().device),
        patch(f"{module}.device.establish_connection", AsyncMock(return_value=fake)),
    ):
        yield fake


@pytest.fixture
def present():
    with patch(
        "custom_components.loy_backpack.bluetooth.async_address_present", return_value=True
    ) as mock:
        yield mock


async def _setup(hass, **options):
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id=ADDR, data={CONF_ADDRESS: ADDR}, options={**BASE, **options}
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def _configure(hass, entry, path: Path | None = None, **options):
    @contextmanager
    def _uploaded(_hass, _file_id):
        yield path

    result = await hass.config_entries.options.async_init(entry.entry_id)
    data = {**BASE, **options}
    if path is not None:
        data["fichier_animation"] = "0" * 32
    with patch("custom_components.loy_backpack.config_flow.process_uploaded_file", _uploaded):
        result = await hass.config_entries.options.async_configure(result["flow_id"], data)
    await hass.async_block_till_done(wait_background_tasks=True)
    return result


def _gif(path: Path, *colors: str) -> Path:
    frames = [Image.new("RGB", (120, 90), color) for color in colors]
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=200, loop=0)
    return path


async def test_original_by_default(hass, client):
    """Sans réglage, rien ne change : le sac reprend sa propre animation."""
    entry = await _setup(hass)
    await entry.runtime_data.async_clear()
    assert client.writes == [protocol.CLEAR]


async def test_icon(hass, client):
    """Une icône choisie s'affiche tout de suite, puis après chaque message."""
    entry = await _setup(hass)
    result = await _configure(hass, entry, animation="heart")
    assert result["type"] is FlowResultType.CREATE_ENTRY
    backpack = entry.runtime_data
    assert backpack.last_gif == render.render_icon("heart")
    assert client.writes[-1] == protocol.FINALIZE
    assert protocol.CLEAR not in client.writes

    await backpack.async_send_gif(render.render_color((255, 0, 0)), 30, "rouge")
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=31))
    await hass.async_block_till_done(wait_background_tasks=True)
    assert backpack.last_message is None
    assert backpack.last_gif == render.render_icon("heart")

    # Changer une couleur ne renvoie rien au sac.
    sent = len(client.writes)
    await _configure(hass, entry, animation="heart", duree=10)
    assert len(client.writes) == sent

    await _configure(hass, entry, animation="sac")
    assert client.writes[-1] == protocol.CLEAR


async def test_own_gif(hass, client, tmp_path):
    """Le GIF envoyé est converti, gardé, et relu après un redémarrage."""
    entry = await _setup(hass)
    assert (await _configure(hass, entry, animation="fichier"))["errors"] == {
        "base": "image_required"
    }
    bad = tmp_path / "bad.gif"
    bad.write_bytes(b"pas une image")
    assert (await _configure(hass, entry, bad, animation="sac"))["errors"] == {
        "base": "invalid_image"
    }
    result = await _configure(hass, entry, _gif(tmp_path / "a.gif", "red", "blue"), animation="sac")
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options["animation"] == "fichier"
    assert "fichier_animation" not in entry.options
    first = entry.runtime_data.default_gif
    with Image.open(BytesIO(first)) as img:
        assert img.size == (64, 64)
        assert img.n_frames == 2

    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.runtime_data.default_gif == first

    # Un autre GIF remplace le premier ; les autres réglages le gardent.
    await _configure(hass, entry, _gif(tmp_path / "b.gif", "green", "white"), animation="fichier")
    second = entry.runtime_data.default_gif
    assert second not in (None, first)
    await _configure(hass, entry, animation="fichier", duree=5)
    assert entry.runtime_data.default_gif == second
    assert await hass.config_entries.async_remove(entry.entry_id)


async def test_back_in_range(hass, client, present):
    """Le sac rallumé reprend l'animation choisie."""
    seen, lost = [], []
    module = "custom_components.loy_backpack.bluetooth"
    with (
        patch(
            f"{module}.async_register_callback",
            side_effect=lambda _h, cb, *_a: seen.append(cb) or (lambda: None),
        ),
        patch(
            f"{module}.async_track_unavailable",
            side_effect=lambda _h, cb, *_a, **_k: lost.append(cb) or (lambda: None),
        ),
    ):
        entry = await _setup(hass, animation="star")
    # Annonce rejouée au démarrage, sac absent : rien n'est envoyé.
    present.return_value = False
    seen[0](_info(), None)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert client.writes == []
    # Sac allumé après le démarrage : une seule fois.
    present.return_value = True
    seen[0](_info(), None)
    await hass.async_block_till_done(wait_background_tasks=True)
    sent = len(client.writes)
    assert client.writes[-1] == protocol.FINALIZE
    seen[0](_info(), None)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len(client.writes) == sent
    lost[0](_info())
    seen[0](_info(), None)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len(client.writes) > sent

    # Message laissé affiché exprès : il n'est pas remplacé.
    backpack = entry.runtime_data
    await backpack.async_send_gif(render.render_color((255, 0, 0)), 0, "rouge")
    sent = len(client.writes)
    lost[0](_info())
    seen[0](_info(), None)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len(client.writes) == sent

    # Message terminé pendant l'absence : l'animation revient au retour du sac.
    await backpack.async_send_gif(render.render_color((255, 0, 0)), 30, "rouge")
    lost[0](_info())
    with patch.object(backpack, "_run", AsyncMock(side_effect=BackpackError("loin"))):
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=31))
        await hass.async_block_till_done(wait_background_tasks=True)
    assert backpack.revert_failed
    seen[0](_info(), None)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert backpack.last_message is None
    assert backpack.last_gif == render.render_icon("star")
