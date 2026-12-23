"""Support for Ecovacs Deebot vacuums."""

from sucks import VacBot

from homeassistant.const import CONF_DEVICE_ID, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from .const import CONF_OVERRIDE_REST_URL, DOMAIN
from .controller import EcovacsConfigEntry, EcovacsController
from .services import async_setup_services
from .util import get_client_device_id

# T90S PRO OMNI (class 298z64) is not in deebot-client 18.9.0. Use the
# unmerged T90S profile from DeebotUniverse/client.py PR 2012 (p5dr5n):
# CleanV2, CleanAreaV2, and map info v2. Not the older T90 Pro profile.
import deebot_client.api_client as _deebot_api_client
import deebot_client.hardware as _deebot_hardware

from .t90s_profile import get_device_info as _t90s_profile

_ORIG_DEVICE_INFO = _deebot_hardware.get_static_device_info


async def _t90s_device_info(class_: str):
    if class_ == "298z64":
        return _t90s_profile()
    return await _ORIG_DEVICE_INFO(class_)


_deebot_hardware.get_static_device_info = _t90s_device_info
_deebot_api_client.get_static_device_info = _t90s_device_info
_deebot_hardware._NOT_FOUND.discard("298z64")

PLATFORMS = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.EVENT,
    Platform.IMAGE,
    Platform.LAWN_MOWER,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
    Platform.VACUUM,
]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Set up the component."""
    async_setup_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: EcovacsConfigEntry) -> None:
    """Set up this integration using UI."""
    controller = EcovacsController(hass, entry)

    entry.async_on_unload(controller.teardown)

    await controller.initialize()

    entry.runtime_data = controller

    async def _async_wait_connect(device: VacBot) -> None:
        await hass.async_add_executor_job(device.connect_and_wait_until_ready)

    for device in controller.legacy_devices:
        entry.async_create_background_task(
            hass=hass,
            target=_async_wait_connect(device),
            name=f"{entry.title}_wait_connect_{device.vacuum['did']}",
        )
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)


async def async_unload_entry(hass: HomeAssistant, entry: EcovacsConfigEntry) -> None:
    """Unload config entry."""
    await hass.config_entries.async_unload_platforms_or_raise(entry, PLATFORMS)


async def async_migrate_entry(hass: HomeAssistant, entry: EcovacsConfigEntry) -> None:
    """Migrate an old entry."""
    if entry.version == 1 and entry.minor_version < 2:
        # Persist the client device ID, which was generated on every start before
        rest_url = entry.data.get(CONF_OVERRIDE_REST_URL)
        device_id = get_client_device_id(hass, rest_url is not None, entry.data)
        hass.config_entries.async_update_entry(
            entry,
            data=entry.data | {CONF_DEVICE_ID: device_id},
            minor_version=2,
        )
