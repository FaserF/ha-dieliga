import importlib
import logging
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import DieligaApiClient
from .const import CONF_LIGA_ID, CONF_REFRESH_TIME, CONF_URL, DOMAIN
from .coordinator import DieligaDataUpdateCoordinator
from .frontend import async_setup_frontend
from .pii_migration import async_sanitize_entry_and_registry

_LOGGER = logging.getLogger(__name__)

PLATFORMS = ["sensor", "binary_sensor", "calendar", Platform.UPDATE]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up dieLiga from a config entry."""
    await async_sanitize_entry_and_registry(hass, entry, "dieLiga")
    _LOGGER.debug("Setting up dieLiga entry with entry_id: %s", entry.entry_id)

    if entry.unique_id is not None and not isinstance(entry.unique_id, str):
        hass.config_entries.async_update_entry(entry, unique_id=str(entry.unique_id))

    base_url = entry.data[CONF_URL]
    liga_id = str(entry.data[CONF_LIGA_ID])

    # Use refresh time from options if available, otherwise default to 12
    refresh_time = entry.options.get(CONF_REFRESH_TIME, 12)

    session = async_get_clientsession(hass)
    client = DieligaApiClient(session, base_url)

    coordinator = DieligaDataUpdateCoordinator(
        hass, client, liga_id, update_interval=timedelta(hours=refresh_time)
    )

    has_fresh_cache = await coordinator.async_load_cache()

    hass.data.setdefault(DOMAIN, {})
    hass.data[DOMAIN][entry.entry_id] = coordinator

    # Pre-import diagnostics to avoid blocking call warning during discovery
    # This is done in the executor to avoid blocking the event loop
    try:
        await hass.async_add_import_executor_job(
            importlib.import_module, f"custom_components.{DOMAIN}.diagnostics"
        )
    except Exception:  # noqa: BLE001 # pylint: disable=broad-except
        _LOGGER.debug("Diagnostics platform not found or failed to import")

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    if not has_fresh_cache:
        entry.async_create_background_task(
            hass,
            coordinator.async_refresh(),
            f"{DOMAIN}_first_refresh_{entry.entry_id}",
        )

    # Add listener to handle options updates
    entry.async_on_unload(entry.add_update_listener(async_update_options))

    show_sidebar = bool(entry.options.get("show_in_sidebar", False))
    entry.async_on_unload(
        await async_setup_frontend(hass, show_in_sidebar=show_sidebar)
    )
    return True


async def async_update_options(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Update options."""
    coordinator: DieligaDataUpdateCoordinator = hass.data[DOMAIN][entry.entry_id]
    refresh_time = entry.options.get(CONF_REFRESH_TIME, 12)
    _LOGGER.debug("Updating refresh interval to %s hours", refresh_time)
    coordinator.update_interval = timedelta(hours=refresh_time)
    await coordinator.async_request_refresh()


async def async_migrate_entry(hass: HomeAssistant, config_entry: ConfigEntry) -> bool:
    """Migrate old entry."""
    _LOGGER.debug("Migrating from version %s", config_entry.version)

    if config_entry.version == 1:
        new_data = {**config_entry.data}
        hass.config_entries.async_update_entry(config_entry, data=new_data, version=2)

    if config_entry.version < 3:
        unique_id = config_entry.unique_id
        if unique_id is not None and not isinstance(unique_id, str):
            unique_id = str(unique_id)
        hass.config_entries.async_update_entry(
            config_entry, unique_id=unique_id, version=3
        )

    _LOGGER.info("Migration to version %s successful", config_entry.version)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload dieLiga config entry."""
    _LOGGER.debug("Unloading dieLiga entry with entry_id: %s", entry.entry_id)

    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)

    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id)

    return unload_ok
