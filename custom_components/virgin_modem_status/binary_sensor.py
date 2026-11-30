"""Binary sensors for Virgin Modem Status."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import VirginConfigEntry, VirginCoordinator
from .entity import VirginEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: VirginConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up binary sensors."""
    coordinator = entry.runtime_data
    async_add_entities(
        [
            VirginDocsisProblemBinarySensor(coordinator),
            VirginReachableBinarySensor(coordinator),
        ]
    )


class VirginDocsisProblemBinarySensor(VirginEntity, BinarySensorEntity):
    """On when the latest DOCSIS event indicates degraded or lost service."""

    _attr_translation_key = "docsis_problem"
    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(self, coordinator: VirginCoordinator) -> None:
        """Initialise the binary sensor."""
        super().__init__(coordinator, "docsis_problem")

    @property
    def is_on(self) -> bool:
        """Return True if the latest event is a known fault."""
        latest = self.coordinator.data.latest
        return bool(latest and latest.is_problem)


class VirginReachableBinarySensor(VirginEntity, BinarySensorEntity):
    """On when the modem's status page answered the last poll."""

    _attr_translation_key = "reachable"
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: VirginCoordinator) -> None:
        """Initialise the binary sensor."""
        super().__init__(coordinator, "reachable")

    @property
    def available(self) -> bool:
        """Stay available so an unreachable modem shows as off, not unavailable."""
        return True

    @property
    def is_on(self) -> bool:
        """Return True if the last poll succeeded."""
        return self.coordinator.last_update_success
