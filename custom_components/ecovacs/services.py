"""Ecovacs services."""

from enum import StrEnum

import probatio

from homeassistant.components.vacuum import DOMAIN as VACUUM_DOMAIN
from homeassistant.core import HomeAssistant, SupportsResponse, callback
from homeassistant.helpers import config_validation as cv, service
from homeassistant.helpers.typing import VolDictType

from .const import DOMAIN


class EcovacsService(StrEnum):
    """Store keys for Ecovacs services."""

    RAW_GET_POSITIONS = "raw_get_positions"
    SET_ROOM_CLEAN_SETTINGS = "set_room_clean_settings"


_SET_ROOM_CLEAN_SETTINGS_SCHEMA: VolDictType = {
    probatio.Required("room"): probatio.Any(int, cv.string),
    probatio.Optional("passes"): probatio.All(
        probatio.Coerce(int), probatio.Range(min=1, max=4)
    ),
    probatio.Optional("suction"): probatio.Any(int, cv.string),
    probatio.Optional("water"): probatio.Any(int, cv.string),
}


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Set up services."""

    # Vacuum Services
    service.async_register_platform_entity_service(
        hass,
        DOMAIN,
        EcovacsService.RAW_GET_POSITIONS,
        entity_domain=VACUUM_DOMAIN,
        schema=None,
        func="async_raw_get_positions",
        supports_response=SupportsResponse.ONLY,
    )
    service.async_register_platform_entity_service(
        hass,
        DOMAIN,
        EcovacsService.SET_ROOM_CLEAN_SETTINGS,
        entity_domain=VACUUM_DOMAIN,
        schema=_SET_ROOM_CLEAN_SETTINGS_SCHEMA,
        func="async_set_room_clean_settings",
    )
