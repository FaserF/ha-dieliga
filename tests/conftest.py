"""Fixtures for tests."""

import pytest


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations, hass):
    """Enable custom integrations and mark frontend/panel_custom as loaded for config flow tests."""
    hass.config.components.update({"http", "frontend", "panel_custom"})
    yield
