"""Connexion Bluetooth au sac (directe ou via un proxy ESPHome)."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import datetime
import logging
import time
from typing import TYPE_CHECKING, Any

from bleak import BleakClient
from bleak.backends.device import BLEDevice
from bleak.exc import BleakError
from bleak_retry_connector import (
    BleakClientWithServiceCache,
    establish_connection,
)
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.event import async_call_later
from homeassistant.util import dt as dt_util

from . import protocol
from .const import ACK_TIMEOUT, CHUNK_DELAY, DISCONNECT_DELAY, NOTIFY_UUID, WRITE_UUID

if TYPE_CHECKING:
    from homeassistant.components.bluetooth import BluetoothServiceInfoBleak

_LOGGER = logging.getLogger(__name__)


class BackpackError(Exception):
    """Erreur de communication avec le sac."""

    def __init__(self, message: str, *, translation_key: str = "communication_error") -> None:
        super().__init__(message)
        self.translation_key = translation_key


class BackpackOutOfRangeError(BackpackError):
    """Le sac n'est pas détecté à portée Bluetooth."""

    def __init__(self, address: str) -> None:
        super().__init__(
            f"Backpack {address} is out of Bluetooth range",
            translation_key="out_of_range",
        )


class LoyBackpack:
    """Pilote un sac LED : envoi de GIF, retour à l'animation par défaut."""

    def __init__(
        self,
        hass: HomeAssistant,
        address: str,
        name: str,
        ble_device_callback: Callable[[], BLEDevice | None],
    ) -> None:
        self.hass = hass
        self._address = address
        self.name = name
        self._ble_device_callback = ble_device_callback
        self._client: BleakClient | None = None
        self._lock = asyncio.Lock()
        self._ack = asyncio.Event()
        self._last_status: int | None = None
        self._sending_block = False
        self._disconnect_cancel: CALLBACK_TYPE | None = None
        self._disconnect_gen: int = 0
        self._revert_cancel: CALLBACK_TYPE | None = None
        self._listeners: list[Callable[[], None]] = []
        # Remplace l'animation enregistrée dans le sac, si elle est choisie dans les réglages.
        self.default_gif: bytes | None = None
        # Retour à l'animation raté (sac loin) : à refaire quand il revient.
        self.revert_failed = False
        self.last_message: str | None = None
        self.last_gif: bytes | None = None
        self.last_gif_updated: datetime | None = None
        self.rssi: int | None = None
        self.last_seen: datetime | None = None
        self.last_transfer_duration: float | None = None

    @property
    def address(self) -> str:
        return self._address

    @property
    def connected(self) -> bool:
        return self._client is not None and self._client.is_connected

    @property
    def has_active_revert(self) -> bool:
        """Indique si un affichage temporaire est en attente de retour."""
        return self._revert_cancel is not None

    @callback
    def update_advertisement(self, info: BluetoothServiceInfoBleak) -> None:
        """Met à jour les métriques Bluetooth (RSSI, dernière détection)."""
        self.rssi = info.rssi
        self.last_seen = dt_util.utcnow()
        self._notify_listeners()

    @callback
    def add_listener(self, listener: Callable[[], None]) -> CALLBACK_TYPE:
        self._listeners.append(listener)

        @callback
        def _remove() -> None:
            if listener in self._listeners:
                self._listeners.remove(listener)

        return _remove

    @callback
    def _notify_listeners(self) -> None:
        for listener in list(self._listeners):
            listener()

    # --- Connexion -----------------------------------------------------------------

    async def _ensure_connected(self) -> BleakClient:
        if self.connected:
            return self._client  # type: ignore[return-value]
        ble_device = self._ble_device_callback()
        if ble_device is None:
            raise BackpackOutOfRangeError(self.address)
        _LOGGER.debug("%s : connexion à %s", self.name, self.address)
        client = await establish_connection(
            BleakClientWithServiceCache,
            ble_device,
            self.name,
            disconnected_callback=self._on_disconnected,
            ble_device_callback=lambda: self._ble_device_callback() or ble_device,
        )
        try:
            await client.start_notify(NOTIFY_UUID, self._on_notify)
        except BaseException:
            try:
                await client.disconnect()
            except BleakError as err:
                _LOGGER.debug(
                    "%s : erreur à la déconnexion après échec start_notify : %s",
                    self.name,
                    err,
                )
            raise
        self._client = client
        self._notify_listeners()
        return client

    def _on_disconnected(self, client: BleakClient) -> None:
        _LOGGER.debug("%s : déconnecté", self.name)
        if self._client is client:
            self._client = None
            self.hass.loop.call_soon_threadsafe(self._notify_listeners)

    def _on_notify(self, _sender: Any, data: bytearray) -> None:
        parsed = protocol.parse_response(data)
        if parsed is not None:
            self._last_status = parsed[1]
        else:
            _LOGGER.debug("%s : trame sans statut : %s", self.name, bytes(data).hex())
            if self._sending_block:
                return  # le vrai accusé de réception du bloc suit
        self._ack.set()

    @callback
    def _cancel_disconnect_timer(self) -> None:
        if self._disconnect_cancel:
            self._disconnect_cancel()
            self._disconnect_cancel = None
        self._disconnect_gen += 1

    @callback
    def _schedule_disconnect(self) -> None:
        self._cancel_disconnect_timer()
        gen = self._disconnect_gen

        async def _trigger(_now: Any = None) -> None:
            await self._delayed_disconnect(gen)

        self._disconnect_cancel = async_call_later(self.hass, DISCONNECT_DELAY, _trigger)

    async def _delayed_disconnect(self, gen: int) -> None:
        async with self._lock:
            if gen != self._disconnect_gen:
                return
            self._disconnect_cancel = None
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
        self._cancel_disconnect_timer()
        if self._revert_cancel:
            self._revert_cancel()
            self._revert_cancel = None
        await self.async_disconnect()

    # --- Envoi ---------------------------------------------------------------------

    async def _write(self, client: BleakClient, packet: bytes, wait_ack: bool) -> None:
        self._ack.clear()
        self._last_status = None
        self._sending_block = len(packet) > 100
        await client.write_gatt_char(WRITE_UUID, packet, response=False)
        if not wait_ack:
            return
        try:
            await asyncio.wait_for(self._ack.wait(), ACK_TIMEOUT)
        except TimeoutError:
            _LOGGER.warning(
                "%s : pas d'accusé de réception après %.1f s",
                self.name,
                ACK_TIMEOUT,
            )
            if len(packet) > 100:
                await asyncio.sleep(CHUNK_DELAY)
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
            self._cancel_disconnect_timer()
            started = time.monotonic()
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
            self.last_transfer_duration = round(time.monotonic() - started, 2)
            self._schedule_disconnect()

    def _gif_packets(self, gif: bytes) -> list[tuple[bytes, bool]]:
        packets = protocol.build_image_packets(gif)
        _LOGGER.debug("%s : envoi de %d octets (%d blocs)", self.name, len(gif), len(packets))
        return [
            (protocol.READY, True),
            *((packet, True) for packet in packets),
            (protocol.FINALIZE, True),
        ]

    async def async_send_gif(
        self, gif: bytes, duration: float = 0, label: str | None = None
    ) -> None:
        """Affiche un GIF ; duration > 0 : retour à l'animation d'origine ensuite."""
        await self._run(self._gif_packets(gif))
        self.last_message = label
        self.last_gif = gif
        self.last_gif_updated = dt_util.utcnow()
        self._set_revert(duration)
        self._notify_listeners()

    async def async_clear(self) -> None:
        """Remet l'animation par défaut : celle des réglages, sinon celle du sac."""
        gif = self.default_gif
        if gif is None:
            await self._run([(protocol.CLEAR, True)])
        else:
            await self._run(self._gif_packets(gif))
        self._set_revert(0)
        self.last_message = None
        self.last_gif = gif
        self.last_gif_updated = dt_util.utcnow()
        self._notify_listeners()

    @callback
    def _set_revert(self, duration: float) -> None:
        self.revert_failed = False
        if self._revert_cancel:
            self._revert_cancel()
            self._revert_cancel = None
        if duration and duration > 0:
            self._revert_cancel = async_call_later(self.hass, duration, self._revert)

    async def async_try_default(self) -> None:
        """Remet l'animation par défaut sans erreur visible si le sac est éteint ou loin."""
        try:
            await self.async_clear()
        except BackpackError as err:
            _LOGGER.debug("%s : animation par défaut non envoyée : %s", self.name, err)

    async def _revert(self, _now: Any = None) -> None:
        self._revert_cancel = None
        try:
            await self.async_clear()
        except BackpackError as err:
            self.revert_failed = True
            _LOGGER.warning("%s : retour à l'animation impossible : %s", self.name, err)
