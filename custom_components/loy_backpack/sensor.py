"""Capteurs de diagnostic Bluetooth du sac (RSSI, dernière détection, durée d'envoi)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
    EntityCategory,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import LoyConfigEntry
from .device import LoyBackpack
from .entity import LoyEntity

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class LoySensorEntityDescription(SensorEntityDescription):
    """Description d'un capteur de diagnostic LOY Backpack."""

    value_fn: Callable[[LoyBackpack], int | float | datetime | None]


SENSORS: tuple[LoySensorEntityDescription, ...] = (
    LoySensorEntityDescription(
        key="rssi",
        translation_key="rssi",
        device_class=SensorDeviceClass.SIGNAL_STRENGTH,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda bp: bp.rssi,
    ),
    LoySensorEntityDescription(
        key="last_seen",
        translation_key="last_seen",
        device_class=SensorDeviceClass.TIMESTAMP,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda bp: bp.last_seen,
    ),
    LoySensorEntityDescription(
        key="last_transfer_duration",
        translation_key="last_transfer_duration",
        device_class=SensorDeviceClass.DURATION,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        suggested_display_precision=2,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda bp: bp.last_transfer_duration,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: LoyConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    backpack = entry.runtime_data
    async_add_entities(LoyDiagnosticSensor(backpack, desc) for desc in SENSORS)


class LoyDiagnosticSensor(LoyEntity, SensorEntity):
    """Capteur de diagnostic rattaché au sac."""

    entity_description: LoySensorEntityDescription

    def __init__(self, backpack: LoyBackpack, description: LoySensorEntityDescription) -> None:
        super().__init__(backpack, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> int | float | datetime | None:
        return self.entity_description.value_fn(self.backpack)
