"""Diagnostics for Virgin Modem Status."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant

from .coordinator import VirginConfigEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: VirginConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry.

    Event messages have the modem/CMTS MAC addresses stripped during parsing,
    and the host is a private LAN address, so nothing needs redacting.
    """
    coordinator = entry.runtime_data
    return {
        "entry": {"data": dict(entry.data), "options": dict(entry.options)},
        "last_update_success": coordinator.last_update_success,
        "events": [event.as_dict() for event in coordinator.data.events],
    }
