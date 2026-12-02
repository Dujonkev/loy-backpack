"""Connexion Bluetooth au sac (directe ou via un proxy ESPHome)."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable

from bleak import BleakClient
from bleak.backends.device import BLEDevice
from bleak.exc import BleakError
from bleak_retry_connector import (
    BleakClientWithServiceCache,
    establish_connection,
)

from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.event import async_call_later

from . import protocol
from .const import ACK_TIMEOUT, CHUNK_DELAY, DISCONNECT_DELAY, NOTIFY_UUID, WRITE_UUID

_LOGGER = logging.getLogger(__name__)


class BackpackError(Exception):
    """Erreur de communication avec le sac."""


class LoyBackpack:
    """Pilote un sac LED : envoi de GIF, retour à l'animation par défaut."""

    def __init__(self, hass: HomeAssistant, ble_device: BLEDevice, name: str) -> None:
        self.hass = hass
        self.name = name
        self._ble_device = ble_device
        self._client: BleakClient | None = None
        self._lock = asyncio.Lock()
        self._ack = asyncio.Event()
        self._last_status: int | None = None
        self._disconnect_cancel: CALLBACK_TYPE | None = None
        self._revert_cancel: CALLBACK_TYPE | None = None
        self._listeners: list[Callable[[], None]] = []
        self.last_message: str | None = None

    @property
    def address(self) -> str:
        return self._ble_device.address

    @property
    def connected(self) -> bool:
        return self._client is not None and self._client.is_connected

    @callback
    def set_ble_device(self, ble_device: BLEDevice) -> None:
        """Met à jour l'appareil (ex. le sac est vu par un autre proxy)."""
        self._ble_device = ble_device

    @callback
    def add_listener(self, listener: Callable[[], None]) -> CALLBACK_TYPE:
        self._listeners.append(listener)
        return lambda: self._listeners.remove(listener)

    @callback
    def _notify_listeners(self) -> None:
        for listener in list(self._listeners):
            listener()

    # --- Connexion -----------------------------------------------------------------

    async def _ensure_connected(self) -> BleakClient:
        if self.connected:
            return self._client  # type: ignore[return-value]
        _LOGGER.debug("%s : connexion à %s", self.name, self.address)
        client = await establish_connection(
            BleakClientWithServiceCache,
            self._ble_device,
            self.name,
            disconnected_callback=self._on_disconnected,
            ble_device_callback=lambda: self._ble_device,
        )
        await client.start_notify(NOTIFY_UUID, self._on_notify)
        self._client = client
        self._notify_listeners()
        return client

    def _on_disconnected(self, _client: BleakClient) -> None:
        _LOGGER.debug("%s : déconnecté", self.name)
        self._client = None
        self.hass.loop.call_soon_threadsafe(self._notify_listeners)

    def _on_notify(self, _sender, data: bytearray) -> None:
        parsed = protocol.parse_response(data)
        if parsed is not None:
            self._last_status = parsed[1]
        self._ack.set()

    @callback
    def _schedule_disconnect(self) -> None:
        if self._disconnect_cancel:
            self._disconnect_cancel()
        self._disconnect_cancel = async_call_later(
            self.hass, DISCONNECT_DELAY, self._delayed_disconnect
        )

    async def _delayed_disconnect(self, _now=None) -> None:
        self._disconnect_cancel = None
        async with self._lock:
            await self.async_disconnect()

    async def async_disconnect(self) -> None:
        client, self._client = self._client, None
        if client is not None and client.is_connected:
            try:
                await client.disconnect()
            except BleakError as err:
                _LOGGER.debug("%s : erreur à la déconnexion : %s", self.name, err)
        self._notify_listeners()

    async def async_shutdown(self) -> None:
        for cancel in (self._disconnect_cancel, self._revert_cancel):
            if cancel:
                cancel()
        self._disconnect_cancel = self._revert_cancel = None
        await self.async_disconnect()

    # --- Envoi ---------------------------------------------------------------------

    async def _write(self, client: BleakClient, packet: bytes, wait_ack: bool) -> None:
        self._ack.clear()
        self._last_status = None
        await client.write_gatt_char(WRITE_UUID, packet, response=False)
        if not wait_ack:
            return
        try:
            await asyncio.wait_for(self._ack.wait(), ACK_TIMEOUT)
        except TimeoutError:
            _LOGGER.debug("%s : pas d'accusé de réception", self.name)
            return
        if self._last_status not in (None, protocol.STATUS_OK):
            raise BackpackError(
                "Le sac a refusé les données : "
                + protocol.STATUS_TEXT.get(self._last_status, hex(self._last_status))
            )
        if len(packet) > 100:  # bloc d'image : on laisse le sac digérer
            await asyncio.sleep(CHUNK_DELAY)

    async def _run(self, packets: list[tuple[bytes, bool]]) -> None:
        async with self._lock:
            for attempt in (1, 2):
                try:
                    client = await self._ensure_connected()
                    for packet, wait_ack in packets:
                        await self._write(client, packet, wait_ack)
                    break
                except (BleakError, TimeoutError) as err:
                    await self.async_disconnect()
                    if attempt == 2:
                        raise BackpackError(
                            f"Impossible de joindre le sac en Bluetooth : {err}"
                        ) from err
                    _LOGGER.debug("%s : nouvel essai après %s", self.name, err)
            self._schedule_disconnect()

    async def async_send_gif(self, gif: bytes, duration: float = 0, label: str | None = None) -> None:
        """Affiche un GIF ; duration > 0 : retour à l'animation d'origine ensuite."""
        packets = protocol.build_image_packets(gif)
        _LOGGER.debug("%s : envoi de %d octets (%d blocs)", self.name, len(gif), len(packets))
        await self._run(
            [(protocol.READY, True)]
            + [(p, True) for p in packets]
            + [(protocol.FINALIZE, True)]
        )
        self.last_message = label
        self._set_revert(duration)
        self._notify_listeners()

    async def async_clear(self) -> None:
        """Remet l'animation par défaut du sac."""
        self._set_revert(0)
        await self._run([(protocol.CLEAR, True)])
        self.last_message = None
        self._notify_listeners()

    @callback
    def _set_revert(self, duration: float) -> None:
        if self._revert_cancel:
            self._revert_cancel()
            self._revert_cancel = None
        if duration and duration > 0:
            self._revert_cancel = async_call_later(self.hass, duration, self._revert)

    async def _revert(self, _now=None) -> None:
        self._revert_cancel = None
        try:
            await self.async_clear()
        except BackpackError as err:
            _LOGGER.warning("%s : retour à l'animation impossible : %s", self.name, err)
