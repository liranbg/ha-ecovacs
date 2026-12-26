"""Register the T90S PRO OMNI (class 298z64) with deebot-client.

deebot-client 18.9.0 has no hardware profile for this class, so its device
lookup is wrapped to return the one in ``t90s_profile``. This replaces library
internals at runtime: remove it once the library ships the class.
"""

# ruff: noqa: SLF001 - clears a private cache in deebot-client

import deebot_client.api_client as _deebot_api_client
import deebot_client.hardware as _deebot_hardware
from deebot_client.models import StaticDeviceInfo

from .t90s_profile import get_device_info

_DEVICE_CLASS = "298z64"
_original_get_static_device_info = _deebot_hardware.get_static_device_info


async def _get_static_device_info(class_: str) -> StaticDeviceInfo | None:
    if class_ == _DEVICE_CLASS:
        return get_device_info()
    return await _original_get_static_device_info(class_)


def install() -> None:
    """Make deebot-client recognize the T90S PRO OMNI."""
    _deebot_hardware.get_static_device_info = _get_static_device_info
    # api_client imported the function by name, so it needs replacing there too.
    _deebot_api_client.get_static_device_info = _get_static_device_info
    _deebot_hardware._NOT_FOUND.discard(_DEVICE_CLASS)
