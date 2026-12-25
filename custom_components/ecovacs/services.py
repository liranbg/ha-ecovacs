"""Ecovacs services."""

from enum import StrEnum

import voluptuous as vol
from homeassistant.components.vacuum import DOMAIN as VACUUM_DOMAIN
from homeassistant.core import HomeAssistant, SupportsResponse, callback
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import service
from homeassistant.helpers.typing import VolDictType

from .const import DOMAIN


class EcovacsService(StrEnum):
    """Store keys for Ecovacs services."""

    RAW_GET_POSITIONS = "raw_get_positions"
    SET_ROOM_CLEAN_SETTINGS = "set_room_clean_settings"


_SET_ROOM_CLEAN_SETTINGS_SCHEMA: VolDictType = {
    vol.Required("room"): vol.Any(int, cv.string),
    vol.Optional("passes"): vol.All(vol.Coerce(int), vol.Range(min=1, max=4)),
    vol.Optional("suction"): vol.Any(int, cv.string),
    vol.Optional("water"): vol.Any(int, cv.string),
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
