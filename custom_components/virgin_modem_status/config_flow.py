"""Config flow for Virgin Modem Status."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import CONF_HOST, CONF_SCAN_INTERVAL
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import VirginApi, VirginApiConnectionError, VirginApiError
from .const import DEFAULT_HOST, DEFAULT_SCAN_INTERVAL, DOMAIN, MIN_SCAN_INTERVAL
from .coordinator import VirginConfigEntry

_LOGGER = logging.getLogger(__name__)


class VirginModemConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Virgin Modem Status."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the modem's address and check it responds."""
        errors: dict[str, str] = {}

        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            # Same format as earlier versions so existing entries still dedupe.
            await self.async_set_unique_id(f"{DOMAIN}:{host}")
            self._abort_if_unique_id_configured()

            api = VirginApi(host, async_get_clientsession(self.hass), timeout=8)
            try:
                await api.async_get_events()
            except VirginApiConnectionError:
                errors["base"] = "cannot_connect"
            except VirginApiError:
                errors["base"] = "invalid_response"
            except Exception:
                _LOGGER.exception("Unexpected error validating modem at %s", host)
                errors["base"] = "unknown"
            else:
                return self.async_create_entry(
                    title=f"Virgin Modem ({host})", data={CONF_HOST: host}
                )

        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema({vol.Required(CONF_HOST): str}),
                user_input or {CONF_HOST: DEFAULT_HOST},
            ),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: VirginConfigEntry) -> OptionsFlow:
        """Return the options flow."""
        return VirginModemOptionsFlow()


class VirginModemOptionsFlow(OptionsFlow):
    """Let the user change how often the modem is polled."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage the options."""
        if user_input is not None:
            return self.async_create_entry(data=user_input)

        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_SCAN_INTERVAL,
                        default=self.config_entry.options.get(
                            CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL
                        ),
                    ): vol.All(
                        selector.NumberSelector(
                            selector.NumberSelectorConfig(
                                min=MIN_SCAN_INTERVAL,
                                max=3600,
                                step=1,
                                unit_of_measurement="s",
                                mode=selector.NumberSelectorMode.BOX,
                            )
                        ),
                        vol.Coerce(int),
                    )
                }
            ),
        )
