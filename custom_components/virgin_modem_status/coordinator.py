"""Data update coordinator for Virgin Modem Status."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_SCAN_INTERVAL
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import DocsisEvent, VirginApi, VirginApiConnectionError, VirginApiError
from .const import DEFAULT_SCAN_INTERVAL, DOMAIN, EVENT_DOCSIS

_LOGGER = logging.getLogger(__name__)

type VirginConfigEntry = ConfigEntry[VirginCoordinator]


@dataclass
class VirginData:
    """Snapshot of the modem's DOCSIS event log."""

    events: list[DocsisEvent]

    @property
    def latest(self) -> DocsisEvent | None:
        """Return the newest event (the modem lists oldest first)."""
        return self.events[-1] if self.events else None


class VirginCoordinator(DataUpdateCoordinator[VirginData]):
    """Poll the modem and announce new DOCSIS events."""

    config_entry: VirginConfigEntry

    def __init__(
        self, hass: HomeAssistant, entry: VirginConfigEntry, api: VirginApi
    ) -> None:
        """Initialise the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(
                seconds=entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
            ),
        )
        self.api = api
        self._seen: set[tuple[str, str]] | None = None

    async def _async_update_data(self) -> VirginData:
        """Fetch the event log from the modem."""
        try:
            events = await self.api.async_get_events()
        except VirginApiConnectionError as err:
            raise UpdateFailed(f"Cannot reach modem at {self.api.host}: {err}") from err
        except VirginApiError as err:
            raise UpdateFailed(f"Unexpected response from modem: {err}") from err

        self._fire_new_events(events)
        return VirginData(events=events)

    def _fire_new_events(self, events: list[DocsisEvent]) -> None:
        """Fire a bus event for each log entry not seen in earlier polls.

        The first poll only records what is already in the log, so a restart
        does not replay up to 20 old events into the logbook.
        """
        keys = {event.key for event in events}
        if self._seen is not None:
            for event in events:
                if event.key not in self._seen:
                    self.hass.bus.async_fire(
                        EVENT_DOCSIS,
                        {"host": self.api.host, **event.as_dict()},
                    )
        self._seen = keys
