"""Test utilities for the Nice integration."""


from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import MockConfigEntry


async def init_integration(hass: HomeAssistant, config_entry: MockConfigEntry) -> None:
    """Initialize the Nice integration."""
    if config_entry.entry_id not in hass.config_entries.async_entry_ids():
        config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
