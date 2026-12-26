"""Diagnostics support for dieLiga."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant


TO_REDACT: set[str] = {
    "entry_id",
    "api_key",
    "token",
    "password",
    "secret",
    "email",
    "username",
    "host",
    "url",
    "ip",
    "ip_address",
    "phone",
}
ISSUE_KEYS_TO_REDACT: set[str] = {
    "api_key",
    "token",
    "password",
    "secret",
    "email",
    "username",
    "host",
    "url",
    "ip",
    "ip_address",
    "phone",
}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    from homeassistant.components.diagnostics import async_redact_data

    from .const import DOMAIN

    coordinator = hass.data[DOMAIN][entry.entry_id]

    diagnostics_data = {
        "config_entry": async_redact_data(entry.as_dict(), TO_REDACT),
        "coordinator_data": {
            "liga_id": coordinator.liga_id,
            "data": async_redact_data(coordinator.data, TO_REDACT),
        },
    }

    return diagnostics_data
