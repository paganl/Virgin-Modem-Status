"""Fixtures for Virgin Modem Status tests."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
)

from custom_components.virgin_modem_status.const import DOMAIN
from homeassistant.const import CONF_HOST

HOST = "192.168.100.1"
STATUS_URL = f"http://{HOST}/getRouterStatus"
FIXTURE = Path(__file__).parent / "fixtures" / "get_router_status.json"


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Allow loading custom integrations in every test."""


@pytest.fixture
def status_payload() -> dict[str, Any]:
    """Return a real (anonymised) getRouterStatus response."""
    return json.loads(FIXTURE.read_text())


@pytest.fixture
def mock_modem(
    aioclient_mock: AiohttpClientMocker, status_payload: dict[str, Any]
) -> AiohttpClientMocker:
    """Serve the fixture from the modem URL."""
    aioclient_mock.get(STATUS_URL, json=status_payload)
    return aioclient_mock


@pytest.fixture
def config_entry() -> MockConfigEntry:
    """Return a config entry for the modem."""
    return MockConfigEntry(
        domain=DOMAIN,
        title=f"Virgin Modem ({HOST})",
        data={CONF_HOST: HOST},
        unique_id=f"{DOMAIN}:{HOST}",
    )
