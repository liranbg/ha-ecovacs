"""T90S override loaded inside a real Home Assistant.

Run with scripts/test_ha.sh, which puts this file next to Home Assistant's own
Ecovacs tests so their fixtures apply. Only the Ecovacs cloud is mocked.
"""

from deebot_client.events import CleanCountEvent
from deebot_client.events.map import CachedMapInfoEvent, Map
from deebot_client.rs.map import RotationAngle
import pytest

from homeassistant.components import vacuum
from homeassistant.components.ecovacs.controller import EcovacsController
from homeassistant.const import ATTR_ENTITY_ID, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .test_vacuum import _prepare_test
from .util import notify_and_wait

pytestmark = [
    pytest.mark.usefixtures("init_integration"),
    pytest.mark.parametrize("device_fixture", ["298z64"]),
]

ENTITY = "vacuum.t90s"


async def test_setup_and_services(hass: HomeAssistant) -> None:
    """init_integration already fails on any error logged during setup."""
    assert hass.states.get(ENTITY) is not None
    assert hass.services.has_service("ecovacs", "set_room_clean_settings")


@pytest.mark.parametrize(
    "passes_areas",
    [(["area_kitchen"], "1,1"), (["area_living_room", "area_kitchen"], "1,2;1,1")],
)
async def test_room_clean_payload(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    controller: EcovacsController,
    passes_areas: tuple[list[str], str],
) -> None:
    """Check the payload that leaves Home Assistant, not a rebuilt one."""
    areas, value = passes_areas
    device = controller.devices[0]
    await notify_and_wait(
        hass,
        device.events,
        CachedMapInfoEvent(
            {
                Map(
                    id="1",
                    name="Main map",
                    using=True,
                    built=True,
                    angle=RotationAngle.DEG_0,
                )
            }
            | {
                Map(
                    id="2",
                    name="Second map",
                    using=False,
                    built=True,
                    angle=RotationAngle.DEG_0,
                )
            }
        ),
    )
    # Two passes, so a pass count leaking into the payload shows up.
    await notify_and_wait(hass, device.events, CleanCountEvent(2))
    _prepare_test(hass, entity_registry, ENTITY)
    assert hass.states.get(ENTITY).state != STATE_UNAVAILABLE
    device._execute_command.reset_mock()

    await hass.services.async_call(
        vacuum.DOMAIN,
        vacuum.SERVICE_CLEAN_AREA,
        {ATTR_ENTITY_ID: ENTITY, "cleaning_area_id": areas},
        blocking=True,
    )

    command = device._execute_command.call_args.args[0]
    assert command.NAME == "clean_V2"
    assert command._args == {
        "act": "start",
        "content": {"type": "freeClean", "value": value},
    }
