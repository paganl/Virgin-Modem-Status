"""Base entity for Virgin Modem Status."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import VirginCoordinator


class VirginEntity(CoordinatorEntity[VirginCoordinator]):
    """An entity belonging to the modem device."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: VirginCoordinator, key: str) -> None:
        """Initialise the entity."""
        super().__init__(coordinator)
        host = coordinator.api.host
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, host)},
            manufacturer="Virgin Media",
            model="Hub (modem mode)",
            name=f"Virgin Modem ({host})",
            configuration_url=f"http://{host}/",
        )
