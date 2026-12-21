import logging
from typing import Any

try:
    import probatio as vol
except ImportError:
    import voluptuous as vol  # type: ignore[no-redef]
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import DieligaApiClient
from .config_flow_base import BaseConfigFlow, BaseOptionsFlow
from .const import (
    CONF_LIGA_ID,
    CONF_REFRESH_TIME,
    CONF_TEAM_NAME,
    CONF_URL,
    DOMAIN,
)

_LOGGER = logging.getLogger(__name__)


class ConfigFlow(BaseConfigFlow, domain=DOMAIN):
    """Handle a config flow for dieliga integration."""

    VERSION = 3

    async def async_step_user(self, user_input: Any = None) -> Any:
        """Handle the user input for the config flow."""
        errors = {}

        if user_input is not None:
            base_url = user_input[CONF_URL]
            liga_id = str(user_input[CONF_LIGA_ID])

            # Basic unique ID based on liga_id
            await self.async_set_unique_id(liga_id)
            self._abort_if_unique_id_configured()

            # Validate connection
            session = async_get_clientsession(self.hass)
            client = DieligaApiClient(session, base_url)
            try:
                await client.async_get_scoreboard(liga_id)
            except Exception:  # noqa: BLE001
                errors["base"] = "cannot_connect"
            else:
                _LOGGER.debug("Validated dieliga integration with liga_id: %s", liga_id)
                return await self.async_finish_with_privacy(
                    title=f"dieLiga {liga_id}", data=user_input
                )

        data_schema = vol.Schema(
            {
                vol.Required(
                    CONF_URL, default="https://www.ost.volleyball-freizeit.de"
                ): str,
                vol.Required(CONF_LIGA_ID, default=1234): int,
                vol.Optional(CONF_TEAM_NAME): str,
            }
        )

        return self.async_show_form(
            step_id="user", data_schema=data_schema, errors=errors
        )

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        """Create the options flow."""
        return OptionsFlowHandler(config_entry)


class OptionsFlowHandler(BaseOptionsFlow):
    """Handle the options flow."""

    def __init__(self, config_entry: config_entries.ConfigEntry):
        """Initialize options flow."""
        super().__init__()
        self._config_entry = config_entry

    async def async_step_init(self, user_input: Any = None) -> Any:
        """Handle options flow."""
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        options = self._config_entry.options
        data = self._config_entry.data
        options_schema = vol.Schema(
            {
                vol.Optional(
                    CONF_TEAM_NAME,
                    default=options.get(CONF_TEAM_NAME, data.get(CONF_TEAM_NAME, "")),
                ): str,
                vol.Optional(
                    CONF_REFRESH_TIME, default=options.get(CONF_REFRESH_TIME, 12)
                ): int,
            }
        )

        return self.async_show_form(step_id="init", data_schema=options_schema)
