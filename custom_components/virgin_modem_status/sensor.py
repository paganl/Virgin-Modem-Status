"""Sensors for Virgin Modem Status."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import RECENT_EVENTS_ATTR_LIMIT
from .coordinator import VirginConfigEntry, VirginCoordinator
from .entity import VirginEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: VirginConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up sensors."""
    coordinator = entry.runtime_data
    async_add_entities(
        [
            VirginLastEventSensor(coordinator),
            VirginLastEventTimeSensor(coordinator),
        ]
    )


class VirginLastEventSensor(VirginEntity, SensorEntity):
    """The latest DOCSIS event message."""

    _attr_translation_key = "last_event"
    # The event list changes often and is large; keep it out of the recorder.
    _unrecorded_attributes = frozenset({"recent_events"})

    def __init__(self, coordinator: VirginCoordinator) -> None:
        """Initialise the sensor."""
        super().__init__(coordinator, "last_event")

    @property
    def native_value(self) -> str | None:
        """Return the latest event message."""
        latest = self.coordinator.data.latest
        return latest.message if latest else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return details of the latest event and the recent log."""
        latest = self.coordinator.data.latest
        recent = self.coordinator.data.events[-RECENT_EVENTS_ATTR_LIMIT:]
        return {
            "priority": latest.priority if latest else None,
            "level": latest.level if latest else None,
            "problem": latest.is_problem if latest else False,
            "recent_events": [event.as_dict() for event in reversed(recent)],
        }


class VirginLastEventTimeSensor(VirginEntity, SensorEntity):
    """When the latest DOCSIS event happened."""

    _attr_translation_key = "last_event_time"
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(self, coordinator: VirginCoordinator) -> None:
        """Initialise the sensor."""
        super().__init__(coordinator, "last_event_time")

    @property
    def native_value(self) -> datetime | None:
        """Return the time of the latest event."""
        latest = self.coordinator.data.latest
        return latest.time if latest else None
