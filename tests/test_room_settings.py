"""Mocked command tests for per-room clean settings.

These load the integration modules without Home Assistant. The package
``__init__`` imports Home Assistant, so the test inserts the two modules
directly.
"""

import importlib.util
from pathlib import Path
import sys
import types

from deebot_client.events import MapSetEvent, RoomsEvent
import pytest

ROOT = Path(__file__).resolve().parents[1]
ECOVACS = ROOT / "custom_components" / "ecovacs"

# Captured getMapSet_V2 room row from DeebotUniverse/client.py issue 1620.
T90_KITCHEN = [
    "1",
    "Kitchen",
    "5",
    "7",
    "4",
    "-875",
    "-1675",
    "1-0-2",
    " ",
    "1",
    "1",
    "0",
]


def _load(name: str):
    package = "custom_components.ecovacs"
    if "custom_components" not in sys.modules:
        parent = types.ModuleType("custom_components")
        parent.__path__ = [str(ROOT / "custom_components")]
        sys.modules["custom_components"] = parent
        component = types.ModuleType(package)
        component.__path__ = [str(ECOVACS)]
        component.__package__ = package
        sys.modules[package] = component
    full_name = f"{package}.{name}"
    spec = importlib.util.spec_from_file_location(full_name, ECOVACS / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    module.__package__ = package
    sys.modules[full_name] = module
    spec.loader.exec_module(module)
    return module


room_settings = _load("room_settings")
t90s_profile = _load("t90s_profile")


class _Bus:
    def __init__(self) -> None:
        self.events: list[object] = []

    def notify(self, event: object) -> None:
        self.events.append(event)


def test_set_command_matches_captured_cleanset() -> None:
    """Write payload is the pull 340 capture, without the app's bdTaskID."""
    command = room_settings.SetRoomCleanSettings("726872002", 0, 1, 1, 2)

    assert command.NAME == "setMapSet_V2"
    assert command._args == {
        "mid": "726872002",
        "subsets": [
            {
                "cleanset": "1,1,2",
                "act": "mod",
                "type": "ar",
                "mssid": "0",
            }
        ],
    }
    assert command._get_payload()["body"]["data"] == command._args
    assert "bdTaskID" not in command._args


def test_get_map_set_publishes_t90_room_config() -> None:
    """Room subsets publish the rooms and their stored settings."""
    bus = _Bus()
    subsets = [
        T90_KITCHEN,
        ["0", "Entrance", "12", "1", "1", "10", "20", "2-1000-1", " ", "0"],
        ["4", "Broken", "0", "1", "2", "0", "0", "not-a-config", " ", "0"],
    ]

    result = room_settings.T90GetMapSetV2._handle_rooms_subsets(
        bus, {"mid": "map-1", "type": "ar"}, subsets, "map-1"
    )

    assert result.state.name == "SUCCESS"
    rooms_event = next(event for event in bus.events if isinstance(event, RoomsEvent))
    assert [room.id for room in rooms_event.rooms] == [1, 0, 4]
    settings = next(
        event
        for event in bus.events
        if isinstance(event, room_settings.RoomCleanSettingsEvent)
    )
    assert settings.map_id == "map-1"
    assert [
        (item.room_id, item.passes, item.suction, item.water) for item in settings.rooms
    ] == [
        (1, 1, 0, 2),
        (0, 2, 1000, 1),
    ]
    assert settings.rooms[0].as_dict() == {
        "id": 1,
        "passes": 1,
        "suction": "normal",
        "water": "medium",
    }


def test_short_subset_does_not_invent_clean_settings() -> None:
    """The legacy room list carries no clean settings."""
    bus = _Bus()
    subsets = [["8", "0", "1", "2", "-100", "200", "1-0-2", "settingName1"]]

    room_settings.T90GetMapSetV2._handle_rooms_subsets(
        bus, {"mid": "map-1", "type": "ar"}, subsets, "map-1"
    )

    assert any(isinstance(event, MapSetEvent) for event in bus.events)
    assert not any(
        isinstance(event, room_settings.RoomCleanSettingsEvent) for event in bus.events
    )


def test_partial_change_keeps_unread_fields() -> None:
    """Omitted values come from the last read."""
    current = room_settings.RoomCleanSetting(
        room_id=0, name="Kitchen", passes=1, suction=0, water=2
    )

    assert room_settings.resolve_room_clean_change(
        current, passes=2, suction=None, water=None
    ) == (2, 0, 2)
    with pytest.raises(ValueError, match="all required"):
        room_settings.resolve_room_clean_change(
            None, passes=2, suction=None, water=None
        )
    odd = room_settings.RoomCleanSetting(
        room_id=0, name="Kitchen", passes=1, suction=0, water=30
    )
    with pytest.raises(ValueError, match="set both explicitly"):
        room_settings.resolve_room_clean_change(odd, passes=2, suction=None, water=None)
    assert room_settings.resolve_room_clean_change(
        odd, passes=None, suction=None, water=1
    ) == (1, 0, 1)


def test_room_name_matches_the_map_not_only_stored_settings() -> None:
    """Rooms resolve by name or id."""
    rooms = [(0, "Kitchen"), (1, "Office")]

    assert room_settings.match_known_room("kitchen", rooms, str.lower) == (0, "Kitchen")
    assert room_settings.match_known_room(1, rooms, str.lower) == (1, "Office")
    with pytest.raises(ValueError, match="unknown"):
        room_settings.match_known_room("attic", rooms, str.lower)
    with pytest.raises(ValueError, match="ambiguous"):
        room_settings.match_known_room("room", [(0, "Room"), (1, "Room")], str.lower)


@pytest.mark.parametrize(
    ("value", "expected"),
    [("quiet", 1000), ("normal", 0), ("max", 1), ("max_plus", 2), (1000, 1000)],
)
def test_parse_suction(value: str | int, expected: int) -> None:
    """Suction names and codes map to fan-speed codes."""
    assert room_settings.parse_suction(value) == expected


def test_parse_suction_rejects_unknown_code() -> None:
    """An unknown suction code is rejected."""
    with pytest.raises(ValueError):
        room_settings.parse_suction(3)


@pytest.mark.parametrize(
    ("value", "expected"),
    [("low", 1), ("medium", 2), ("high", 3), ("ultrahigh", 4), (2, 2)],
)
def test_parse_water(value: str | int, expected: int) -> None:
    """Water names and codes map to water levels."""
    assert room_settings.parse_water(value) == expected


def test_parse_water_rejects_custom_amount() -> None:
    """The 0-50 custom amount is not a map level."""
    with pytest.raises(ValueError):
        room_settings.parse_water(30)


def test_profile_reads_map_sets_with_the_t90_command() -> None:
    """The profile reads map sets with the settings-aware command."""
    info = t90s_profile.get_device_info()
    assert info.capabilities.map.set.execute is room_settings.T90GetMapSetV2


def test_command_accepted_requires_ret_ok() -> None:
    """Only an ok response counts as accepted."""
    assert room_settings.command_accepted({"ret": "ok", "resp": {}})
    assert not room_settings.command_accepted({})
    assert not room_settings.command_accepted(None)
