"""Tests for setup, entities and events."""

from __future__ import annotations

from typing import Any

from aiohttp import ClientError
from freezegun.api import FrozenDateTimeFactory
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_capture_events,
    async_fire_time_changed,
)
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
)

from custom_components.virgin_modem_status.const import (
    DEFAULT_SCAN_INTERVAL,
    EVENT_DOCSIS,
    OID_EVENT_LEVEL,
    OID_EVENT_TEXT,
    OID_EVENT_TIME,
)
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .conftest import STATUS_URL


def _entity_id(
    hass: HomeAssistant, domain: str, key: str, entry: MockConfigEntry
) -> str:
    entity_id = er.async_get(hass).async_get_entity_id(
        domain, "virgin_modem_status", f"{entry.entry_id}_{key}"
    )
    assert entity_id, f"no {domain} entity for {key}"
    return entity_id


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def test_setup_and_entities(
    hass: HomeAssistant,
    mock_modem: AiohttpClientMocker,
    config_entry: MockConfigEntry,
) -> None:
    """Entities reflect the latest event in the log."""
    await hass.config.async_set_time_zone("Europe/London")
    await _setup(hass, config_entry)
    assert config_entry.state is ConfigEntryState.LOADED

    last_event = hass.states.get(_entity_id(hass, "sensor", "last_event", config_entry))
    assert (
        last_event.state == "DHCP RENEW WARNING - Field invalid in response v4 option"
    )
    assert last_event.attributes["priority"] == "error"
    assert last_event.attributes["level"] == 4
    assert last_event.attributes["problem"] is False
    assert len(last_event.attributes["recent_events"]) == 10
    assert last_event.attributes["recent_events"][0]["message"] == last_event.state
    assert "CM-MAC" not in str(last_event.attributes)

    last_time = hass.states.get(
        _entity_id(hass, "sensor", "last_event_time", config_entry)
    )
    assert last_time.state == "2026-11-30T10:35:05+00:00"

    problem = hass.states.get(
        _entity_id(hass, "binary_sensor", "docsis_problem", config_entry)
    )
    assert problem.state == STATE_OFF

    reachable = hass.states.get(
        _entity_id(hass, "binary_sensor", "reachable", config_entry)
    )
    assert reachable.state == STATE_ON

    assert await hass.config_entries.async_unload(config_entry.entry_id)
    assert config_entry.state is ConfigEntryState.NOT_LOADED


async def test_setup_retries_when_unreachable(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    config_entry: MockConfigEntry,
) -> None:
    """Setup is retried later if the modem does not answer."""
    aioclient_mock.get(STATUS_URL, exc=ClientError())
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    assert config_entry.state is ConfigEntryState.SETUP_RETRY


async def test_new_event_fires_and_sets_problem(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    status_payload: dict[str, Any],
    config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Only events that appear after startup are fired."""
    aioclient_mock.get(STATUS_URL, json=status_payload)
    events = async_capture_events(hass, EVENT_DOCSIS)
    await _setup(hass, config_entry)
    assert events == []

    # The modem log rolls: oldest row drops off, a T4 time-out is appended.
    rolled = {}
    for i in range(2, 21):
        for prefix in (OID_EVENT_TIME, OID_EVENT_LEVEL, OID_EVENT_TEXT):
            rolled[f"{prefix}{i - 1}"] = status_payload[f"{prefix}{i}"]
    rolled[f"{OID_EVENT_TIME}20"] = "30/11/2026 12:00:00"
    rolled[f"{OID_EVENT_LEVEL}20"] = "3"
    rolled[f"{OID_EVENT_TEXT}20"] = (
        "Received Response to Broadcast Maintenance Request, But no Unicast "
        "Maintenance opportunities received - T4 time out;CM-MAC=00:00:00:00:00:00;"
    )
    aioclient_mock.clear_requests()
    aioclient_mock.get(STATUS_URL, json=rolled)

    freezer.tick(DEFAULT_SCAN_INTERVAL + 1)
    async_fire_time_changed(hass)
    await hass.async_block_till_done()

    assert len(events) == 1
    assert events[0].data["priority"] == "critical"
    assert events[0].data["problem"] is True
    assert events[0].data["message"].endswith("T4 time out")

    problem = hass.states.get(
        _entity_id(hass, "binary_sensor", "docsis_problem", config_entry)
    )
    assert problem.state == STATE_ON


async def test_modem_goes_offline(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    status_payload: dict[str, Any],
    config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """When polling fails, reachable turns off and the rest go unavailable."""
    aioclient_mock.get(STATUS_URL, json=status_payload)
    await _setup(hass, config_entry)

    aioclient_mock.clear_requests()
    aioclient_mock.get(STATUS_URL, exc=ClientError())
    freezer.tick(DEFAULT_SCAN_INTERVAL + 1)
    async_fire_time_changed(hass)
    await hass.async_block_till_done()

    reachable = hass.states.get(
        _entity_id(hass, "binary_sensor", "reachable", config_entry)
    )
    assert reachable.state == STATE_OFF
    last_event = hass.states.get(_entity_id(hass, "sensor", "last_event", config_entry))
    assert last_event.state == STATE_UNAVAILABLE
