"""Config flow and options flow for dieLiga integration."""

from __future__ import annotations

import logging
import re
from typing import Any

try:
    import probatio as vol
except ImportError:
    import voluptuous as vol  # type: ignore[no-redef]
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import DieligaApiClient
from .config_flow_base import (
    BaseConfigFlow,
    BaseOptionsFlow,
    build_number_selector,
    build_select_selector,
    build_text_selector,
    build_url_selector,
)
from .const import (
    CONF_LIGA_ID,
    CONF_REFRESH_TIME,
    CONF_TEAM_NAME,
    CONF_URL,
    DOMAIN,
)

_LOGGER = logging.getLogger(__name__)
_LIGA_URL_RE = re.compile(
    r"^(https?://[^/]+).*?/(?:summary|schedule|liga|table)/(\d+)", re.I
)


def parse_dieliga_url(base_url: str, liga_id: Any) -> tuple[str, str]:
    """Allow pasting a full dieLiga URL into base_url to auto-extract base_url and liga_id."""
    raw = str(base_url or "").strip()
    if m := _LIGA_URL_RE.search(raw):
        return m.group(1).rstrip("/"), m.group(2)
    if isinstance(liga_id, (int, float)) and float(liga_id).is_integer():
        return raw.rstrip("/"), str(int(liga_id))
    return raw.rstrip("/"), str(liga_id).strip()


class ConfigFlow(BaseConfigFlow, domain=DOMAIN):
    """Handle a config flow for dieLiga integration."""

    VERSION = 3

    def __init__(self) -> None:
        self._base_url: str = "https://www.ost.volleyball-freizeit.de"
        self._liga_id: str = ""
        self._teams: list[str] = []
        self._league_name: str = ""

    async def async_step_user(self, user_input: Any = None) -> Any:
        """Handle initial step (accepts portal URL or full league URL)."""
        errors: dict[str, str] = {}

        if user_input is not None:
            base_url, liga_id = parse_dieliga_url(
                user_input[CONF_URL], user_input[CONF_LIGA_ID]
            )
            await self.async_set_unique_id(liga_id)
            self._abort_if_unique_id_configured()

            session = async_get_clientsession(self.hass)
            client = DieligaApiClient(session, base_url)
            try:
                scoreboard = await client.async_get_scoreboard(liga_id)
            except Exception:  # noqa: BLE001
                errors["base"] = "cannot_connect"
            else:
                self._base_url = base_url
                self._liga_id = liga_id
                self._league_name = str(
                    scoreboard.get("league") or f"dieLiga {liga_id}"
                )
                self._teams = [
                    str(t.get("name", "")).strip()
                    for t in (scoreboard.get("teams") or [])
                    if t.get("name")
                ]
                preset_team = str(user_input.get(CONF_TEAM_NAME) or "").strip()
                if preset_team or not self._teams:
                    return await self.async_finish_with_privacy(
                        title=f"{self._league_name} — {preset_team}"
                        if preset_team
                        else self._league_name,
                        data={
                            CONF_URL: base_url,
                            CONF_LIGA_ID: int(liga_id),
                            CONF_TEAM_NAME: preset_team,
                        },
                    )
                return await self.async_step_team()

        data_schema = vol.Schema(
            {
                vol.Required(CONF_URL, default=self._base_url): build_url_selector(),
                vol.Required(CONF_LIGA_ID, default=1234): build_number_selector(
                    1, 999999
                ),
                vol.Optional(CONF_TEAM_NAME): build_text_selector(),
            }
        )
        return self.async_show_start_screen(data_schema, errors=errors)

    async def async_step_team(self, user_input: Any = None) -> Any:
        """Interactive live team picker populated from the fetched scoreboard."""
        if user_input is not None:
            team = str(user_input.get(CONF_TEAM_NAME) or "").strip()
            title = f"{self._league_name} — {team}" if team else self._league_name
            return await self.async_finish_with_privacy(
                title=title,
                data={
                    CONF_URL: self._base_url,
                    CONF_LIGA_ID: int(self._liga_id),
                    CONF_TEAM_NAME: team,
                },
            )
        options = [{"value": t, "label": t} for t in self._teams]
        return self.async_show_form(
            step_id="team",
            data_schema=vol.Schema(
                {
                    vol.Optional(
                        CONF_TEAM_NAME, default=self._teams[0] if self._teams else ""
                    ): build_select_selector(options)
                }
            ),
            description_placeholders={"league": self._league_name},
        )

    async def async_step_reconfigure(self, user_input: Any = None) -> Any:
        """Reconfigure portal URL, league ID, or team name."""
        entry = self._get_reconfigure_entry()
        if user_input is not None:
            base_url, liga_id = parse_dieliga_url(
                user_input[CONF_URL], user_input[CONF_LIGA_ID]
            )
            return await self.async_reconfigure_entry(
                {
                    CONF_URL: base_url,
                    CONF_LIGA_ID: int(liga_id),
                    CONF_TEAM_NAME: str(user_input.get(CONF_TEAM_NAME) or "").strip(),
                }
            )
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_URL, default=entry.data.get(CONF_URL, self._base_url)
                ): build_url_selector(),
                vol.Required(
                    CONF_LIGA_ID, default=int(entry.data.get(CONF_LIGA_ID, 1234))
                ): build_number_selector(1, 999999),
                vol.Optional(
                    CONF_TEAM_NAME, default=entry.data.get(CONF_TEAM_NAME, "")
                ): build_text_selector(),
            }
        )
        return self.async_show_form(step_id="reconfigure", data_schema=schema)

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        """Create the options flow."""
        return OptionsFlowHandler()


class OptionsFlowHandler(BaseOptionsFlow):
    """Handle the options flow."""

    async def async_step_init(self, user_input: Any = None) -> Any:
        """Handle options flow."""
        if user_input is not None:
            return self.async_save_options(user_input)

        options_schema = vol.Schema(
            {
                vol.Optional(
                    CONF_TEAM_NAME,
                    default=str(self.get_option(CONF_TEAM_NAME, "")),
                ): build_text_selector(),
                vol.Optional(
                    CONF_REFRESH_TIME,
                    default=int(self.get_option(CONF_REFRESH_TIME, 12)),
                ): build_number_selector(1, 168, step=1, unit="h"),
            }
        )
        return self.async_show_form(step_id="init", data_schema=options_schema)
