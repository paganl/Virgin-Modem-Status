"""Describe Virgin Modem Status events in the logbook."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from homeassistant.components.logbook import (
    LOGBOOK_ENTRY_MESSAGE,
    LOGBOOK_ENTRY_NAME,
)
from homeassistant.core import Event, HomeAssistant, callback

from .const import DOMAIN, EVENT_DOCSIS


@callback
def async_describe_events(
    hass: HomeAssistant,
    async_describe_event: Callable[[str, str, Callable[[Event], dict[str, str]]], None],
) -> None:
    """Describe logbook events."""

    @callback
    def async_describe_docsis_event(event: Event) -> dict[str, str]:
        data: dict[str, Any] = event.data
        priority = (data.get("priority") or "event").upper()
        return {
            LOGBOOK_ENTRY_NAME: f"Virgin Modem ({data.get('host', '')})",
            LOGBOOK_ENTRY_MESSAGE: f"{priority}: {data.get('message', '')}",
        }

    async_describe_event(DOMAIN, EVENT_DOCSIS, async_describe_docsis_event)
