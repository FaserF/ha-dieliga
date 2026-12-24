"""Tests for dieLiga config flow."""

from unittest.mock import AsyncMock, patch

import pytest
from homeassistant import config_entries, data_entry_flow
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.dieliga.const import DOMAIN


@pytest.mark.asyncio
async def test_flow_user_init(hass):
    """Test the user initiated flow."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] == data_entry_flow.FlowResultType.FORM
    assert result["step_id"] == "user"


@pytest.mark.asyncio
async def test_flow_user_success(hass, aioclient_mock):
    """Test successful flow."""
    url = "https://www.ost.volleyball-freizeit.de/schedule/summary/1234?output=xml"
    aioclient_mock.get(url, text="<results><league>Test</league></results>")

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )

    with patch("custom_components.dieliga.async_setup_entry", return_value=True):
        result2 = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {
                "base_url": "https://www.ost.volleyball-freizeit.de",
                "liga_id": 1234,
                "team_name": "Team 1",
            },
        )

        if result2.get("step_id") == "team":
            result2 = await hass.config_entries.flow.async_configure(
                result2["flow_id"], {"team_name": "Team 1"}
            )
        if result2.get("step_id") == "privacy":
            result2 = await hass.config_entries.flow.async_configure(
                result2["flow_id"], {"privacy_accepted": True}
            )
        await hass.async_block_till_done()
    assert result2["type"] == data_entry_flow.FlowResultType.CREATE_ENTRY
    assert result2["title"] == "Test — Team 1"
    assert result2["data"] == {
        "base_url": "https://www.ost.volleyball-freizeit.de",
        "liga_id": 1234,
        "team_name": "Team 1",
    }


@pytest.mark.asyncio
async def test_flow_user_cannot_connect(hass, aioclient_mock):
    """Test flow with connection error."""
    url = "https://www.ost.volleyball-freizeit.de/schedule/summary/1234?output=xml"
    aioclient_mock.get(url, status=500)

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )

    result2 = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            "base_url": "https://www.ost.volleyball-freizeit.de",
            "liga_id": 1234,
        },
    )

    assert result2["type"] == data_entry_flow.FlowResultType.FORM
    assert result2["errors"] == {"base": "cannot_connect"}


@pytest.mark.asyncio
async def test_setup_and_unload_entry(hass, aioclient_mock):
    """Test setting up and cleanly unloading a config entry."""
    url = "https://www.ost.volleyball-freizeit.de/schedule/summary/1234?output=xml"
    aioclient_mock.get(url, text="<results><league>Test</league></results>")
    aioclient_mock.get(
        "https://www.ost.volleyball-freizeit.de/schedule/schedule/1234?output=xml",
        text="<results><day_of_play></day_of_play></results>",
    )
    aioclient_mock.get(
        "https://api.github.com/repos/FaserF/ha-dieliga/releases?per_page=30",
        json=[],
    )
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            "base_url": "https://www.ost.volleyball-freizeit.de",
            "liga_id": 1234,
            "team_name": "Team 1",
        },
    )
    entry.add_to_hass(hass)

    with patch(
        "custom_components.dieliga.async_setup_frontend",
        new=AsyncMock(return_value=lambda: None),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        assert entry.state is config_entries.ConfigEntryState.LOADED

        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()
        assert entry.state is config_entries.ConfigEntryState.NOT_LOADED
