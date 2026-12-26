"""Ecovacs image entities."""

from typing import cast, override

from deebot_client.capabilities import CapabilityMap
from deebot_client.device import Device
from deebot_client.events import PositionsEvent, RoomsEvent
from deebot_client.events.map import CachedMapInfoEvent, MapChangedEvent
from deebot_client.map import Map
from deebot_client.rs.map import PositionType

from homeassistant.components.image import ImageEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityDescription
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .controller import EcovacsConfigEntry
from .entity import EcovacsEntity
from .room_labels import add_robot_heading, add_room_labels
from .trace_fix import fix_trace_svg


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: EcovacsConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add entities for passed config_entry in HA."""
    controller = config_entry.runtime_data
    entities = [
        EcovacsMap(device, caps, hass)
        for device in controller.devices
        if (caps := device.capabilities.map)
    ]

    if entities:
        async_add_entities(entities)


class EcovacsMap(
    EcovacsEntity[CapabilityMap],
    ImageEntity,
):
    """Ecovacs map."""

    _attr_content_type = "image/svg+xml"

    def __init__(
        self,
        device: Device,
        capability: CapabilityMap,
        hass: HomeAssistant,
    ) -> None:
        """Initialize entity."""
        super().__init__(device, capability, hass=hass)
        self._attr_extra_state_attributes = {}
        self._map = cast(Map, self._device.map)
        self._room_names: dict[int, str] = {}
        self._heading: int | None = None

    entity_description = EntityDescription(
        key="map",
        translation_key="map",
    )

    @override
    def image(self) -> bytes | None:
        """Return bytes of image or None."""
        if svg := self._map.get_svg_map():
            svg = fix_trace_svg(svg)
            svg = add_room_labels(svg, self._room_names)
            svg = add_robot_heading(svg, self._heading)
            return svg.encode()

        return None

    @override
    async def async_added_to_hass(self) -> None:
        """Set up the event listeners now that hass is ready."""
        await super().async_added_to_hass()

        async def on_info(event: CachedMapInfoEvent) -> None:
            for map_obj in event.maps:
                if map_obj.using:
                    self._attr_extra_state_attributes["map_name"] = map_obj.name

        async def on_changed(event: MapChangedEvent) -> None:
            self._attr_image_last_updated = event.when
            self.async_write_ha_state()

        async def on_rooms(event: RoomsEvent) -> None:
            names = {
                room.id: room.name.strip()
                for room in event.rooms
                if getattr(room, "name", "") and room.name.strip()
            }
            if names == self._room_names:
                return
            self._room_names = names
            self._attr_image_last_updated = dt_util.utcnow()
            self.async_write_ha_state()

        async def on_position(event: PositionsEvent) -> None:
            heading = next(
                (
                    int(pos.a)
                    for pos in event.positions
                    if pos.type == PositionType.DEEBOT
                ),
                None,
            )
            if heading is None or heading == self._heading:
                return
            self._heading = heading
            self._attr_image_last_updated = dt_util.utcnow()
            self.async_write_ha_state()

        self._subscribe(self._capability.cached_info.event, on_info)
        self._subscribe(self._capability.changed.event, on_changed)
        if self._capability.rooms:
            self._subscribe(self._capability.rooms.event, on_rooms)
        if self._capability.position:
            self._subscribe(self._capability.position.event, on_position)

    @override
    async def async_update(self) -> None:
        """Update the entity.

        Only used by the generic entity update service.
        """
        await super().async_update()
        self._map.refresh()
