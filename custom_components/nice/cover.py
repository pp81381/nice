"""Support for Nice Tubular Motor covers."""

from homeassistant.components.cover import (
    ATTR_POSITION,
    CoverDeviceClass,
    CoverEntity,
    CoverEntityFeature,
)
from homeassistant.components.cover.const import DOMAIN as COVER_DOMAIN
from homeassistant.core import HomeAssistant
from homeassistant.helpers import service
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from nicett6.command_code import simple_command_code_names
from nicett6.tt6_cover import TT6Cover
import probatio as vol

from .const import (
    DOMAIN,
    SERVICE_REFRESH_POSITION,
    SERVICE_SEND_SIMPLE_COMMAND,
    SERVICE_SET_DROP_PERCENT,
)
from .runtime_data import EntityUpdater, NiceConfigEntry, NiceRuntimeData


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: NiceConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the cover(s)."""
    nd: NiceRuntimeData = config_entry.runtime_data

    for se in config_entry.subentries.values():
        cover_id = se.subentry_id
        ncd = nd.covers[cover_id]
        entities = [
            NiceCover(
                cover_id,
                ncd.tt6_cover,
                ncd.has_inverse_endpoints,
                ncd.has_inverse_semantics,
            )
        ]
        async_add_entities(
            entities, update_before_add=False, config_subentry_id=se.subentry_id
        )

    service.async_register_platform_entity_service(
        hass,
        DOMAIN,
        SERVICE_SET_DROP_PERCENT,
        entity_domain=COVER_DOMAIN,
        schema={
            vol.Required("drop_percent"): vol.All(
                vol.Coerce(float), vol.Range(min=0.0, max=100.0)
            )
        },
        func="async_set_drop_percent",
    )

    simple_commands = [cn.lower() for cn in simple_command_code_names()]
    service.async_register_platform_entity_service(
        hass,
        DOMAIN,
        SERVICE_SEND_SIMPLE_COMMAND,
        entity_domain=COVER_DOMAIN,
        schema={vol.Required("command"): vol.In(simple_commands)},
        func="async_send_simple_command",
    )

    service.async_register_platform_entity_service(
        hass,
        DOMAIN,
        SERVICE_REFRESH_POSITION,
        entity_domain=COVER_DOMAIN,
        schema={},
        func="async_refresh_position",
    )


class NiceCover(CoverEntity):
    """Representation of a Cover driven by a Nice Tubular Motor."""

    def __init__(
        self,
        cover_id: str,
        tt6_cover: TT6Cover,
        has_inverse_endpoints: bool,
        has_inverse_semantics: bool,
    ) -> None:
        """Create HA entity representing a cover."""
        self._attr_unique_id = cover_id
        self._tt6_cover: TT6Cover = tt6_cover
        self._has_inverse_endpoints = has_inverse_endpoints
        self._has_inverse_semantics = has_inverse_semantics
        self._attr_has_entity_name = True
        self._attr_name = None
        self._attr_is_closed = None  # Not initialised by CoverEntity
        self._attr_should_poll = False
        self._attr_device_class = CoverDeviceClass.SHADE
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, cover_id)})
        self._updater = EntityUpdater(self.handle_update)
        self._attr_supported_features = (
            CoverEntityFeature.OPEN
            | CoverEntityFeature.CLOSE
            | CoverEntityFeature.STOP
            | CoverEntityFeature.SET_POSITION
        )

    async def async_open_cover(self, **kwargs) -> None:
        """Open the cover."""
        await self.async_send_simple_command("move_up")

    async def async_close_cover(self, **kwargs) -> None:
        """Close the cover."""
        await self.async_send_simple_command("move_down")

    async def async_stop_cover(self, **kwargs) -> None:
        """Stop the cover."""
        await self.async_send_simple_command("stop")

    async def async_set_cover_position(self, **kwargs) -> None:
        """
        Move to an int position - 0 is closed, 100 is fully open.

        Normally:
        - Controller interprets 1000 as fully up
        - ATTR_POSITION of 100 (open) should map to POS of 1000 (up)
        - ATTR_POSITION of 0 (closed) should map to POS of 0 (down)
        With inverse endpoints:
        - Controller interprets 1000 as fully down
        - ATTR_POSITION of 100 (open) should map to POS of 0 (up)
        - ATTR_POSITION of 0 (closed) should map to POS of 1000 (down)
        """
        pos: int = (
            1000 - kwargs[ATTR_POSITION] * 10
            if self._has_inverse_endpoints
            else kwargs[ATTR_POSITION] * 10
        )
        await self._tt6_cover.send_pos_command(pos)

    async def async_set_drop_percent(self, drop_percent: float) -> None:
        """
        Move to a percent position (thousandths accuracy) - 100% is fully down.

        Normally:
        - Controller interprets 1000 as fully up
        - drop_percent of 100 (fully down) should map to POS of 0
        - drop_percent of 0 (fully up) should map to POS of 1000
        With inverse endpoints:
        - Controller interprets 1000 as fully down
        - drop_percent of 100 (fully down) should map to POS of 1000
        - drop_percent of 0 (fully up) should map to POS of 0
        """
        scaled_drop_percent: int = round(drop_percent * 10.0)
        pos: int = (
            scaled_drop_percent
            if self._has_inverse_endpoints
            else 1000 - scaled_drop_percent
        )
        await self._tt6_cover.send_pos_command(pos)

    async def async_send_simple_command(self, command: str) -> None:
        """Send a simple command to the Cover."""
        await self._tt6_cover.send_simple_command(command.upper())

    async def async_refresh_position(self) -> None:
        """Send a request for the current position."""
        await self._tt6_cover.send_pos_request()

    async def async_added_to_hass(self) -> None:
        """Register the EntityUpdater for run time data notifications."""
        self._tt6_cover.cover.attach(self._updater)

    async def async_will_remove_from_hass(self) -> None:
        """De-register the EntityUpdater from run time data notifications."""
        self._tt6_cover.cover.detach(self._updater)

    async def handle_update(self) -> None:
        """
        Handle an update of the underlying Cover.

        Called via the EntityUpdater whenever the underlying run time data updates.
        """
        if self._has_inverse_semantics:
            self._attr_is_opening = self._tt6_cover.cover.is_going_down
            self._attr_is_closing = self._tt6_cover.cover.is_going_up
            self._attr_is_closed = self._tt6_cover.cover.is_fully_up
            if self._attr_is_opening:
                self._attr_icon = "mdi:arrow-down-box"
            elif self._attr_is_closing:
                self._attr_icon = "mdi:arrow-up-box"
            elif self._attr_is_closed:
                self._attr_icon = "mdi:projector-screen-variant-off-outline"
            else:
                self._attr_icon = "mdi:projector-screen-variant-outline"
        else:
            self._attr_is_opening = self._tt6_cover.cover.is_going_up
            self._attr_is_closing = self._tt6_cover.cover.is_going_down
            self._attr_is_closed = self._tt6_cover.cover.is_fully_down
        native_cover_pos = self._tt6_cover.cover.pos
        self._attr_current_cover_position = (
            (1000 - native_cover_pos) // 10
            if self._has_inverse_endpoints
            else (native_cover_pos) // 10
        )
        drop_percent_scaled: float = (
            native_cover_pos / 10.0
            if self._has_inverse_endpoints
            else (1000.0 - native_cover_pos) / 10.0
        )
        self._attr_extra_state_attributes = {
            "drop_percent": drop_percent_scaled,
            "native_cover_position": native_cover_pos,
        }
        self.async_write_ha_state()
