"""Per-room clean settings for the T90S PRO OMNI.

Read path: ``getMapSet_V2`` room subsets. deebot-client 18.9.0 documents
field 8 (index 7) as ``<count>-<speed>-<water>``
(``deebot_client/commands/json/map/__init__.py``). A T90 Pro Omni capture
uses that field, for example ``1-0-2``
(DeebotUniverse/client.py issue 1620). ecovacs-deebot.js splits the same
index the same way (``library/950type/vacBot.js``, ``handleMapSet_V2``).

Write path: ``setMapSet_V2`` with one subset
``{"cleanset": "<count>,<speed>,<water>", "act": "mod", "type": "ar", "mssid"}``.
Captured on a map-v2 bot (T10 PLUS, DeebotUniverse/client.py pull 340);
the robot answered ``{"code": 0, "msg": "ok"}`` for ``cleanset`` ``1,1,2``.
ecovacs-deebot.js ``mapInfo.js`` reads that comma string as clean count,
fan-speed code, then water level. Fan-speed codes are
``FanSpeedLevel`` (1000/0/1/2). Water levels are ``WaterAmount`` (1-4),
the same scale as ``setWaterInfo`` ``amount`` in that capture.
``bdTaskID`` is an app correlation id; this library's other set commands
omit it, and those commands already work on this robot.
"""

from dataclasses import dataclass
from typing import Any

from deebot_client.commands.json.common import ExecuteCommand
from deebot_client.commands.json.map import GetMapSetV2
from deebot_client.events.base import Event
from deebot_client.events.fan_speed import FanSpeedLevel
from deebot_client.events.water_info import WaterAmount
from deebot_client.logging_filter import get_logger
from deebot_client.message import HandlingResult, HandlingState

_LOGGER = get_logger(__name__)

# 1-based field 8 in GetMapSetV2._handle_rooms_subsets.
_CLEAN_CONFIG_INDEX = 7
_MIN_PASSES = 1
_MAX_PASSES = 4
_T90S_CLASS = "298z64"

_SUCTION_BY_NAME = {level.name.lower(): int(level) for level in FanSpeedLevel}
_SUCTION_CODES = frozenset(_SUCTION_BY_NAME.values())
_WATER_BY_NAME = {amount.name.lower(): int(amount) for amount in WaterAmount}
_WATER_CODES = frozenset(_WATER_BY_NAME.values())


@dataclass(frozen=True, kw_only=True)
class RoomCleanSetting:
    """One room's stored passes, suction code, and water level."""

    room_id: int
    name: str
    passes: int
    suction: int
    water: int

    def as_dict(self) -> dict[str, Any]:
        """JSON-friendly view for the vacuum state attribute."""
        return {
            "id": self.room_id,
            "passes": self.passes,
            "suction": suction_name(self.suction),
            "water": water_name(self.water),
        }


@dataclass(frozen=True, kw_only=True)
class RoomCleanSettingsEvent(Event):
    """Rooms whose map subset included a clean-config field."""

    map_id: str
    rooms: tuple[RoomCleanSetting, ...]


def parse_clean_config(value: object) -> tuple[int, int, int] | None:
    """Parse ``<count>-<speed>-<water>``. Return None when it is not that shape."""
    parts = str(value).strip().split("-")
    if len(parts) != 3 or not all(part.isdecimal() for part in parts):
        return None
    return int(parts[0]), int(parts[1]), int(parts[2])


def suction_name(code: int) -> str:
    """Return the fan-speed name, or the raw code if it is not a known level."""
    for level in FanSpeedLevel:
        if int(level) == code:
            return level.name.lower()
    return str(code)


def water_name(code: int) -> str:
    """Return the water-level name, or the raw code if it is not 1-4."""
    for amount in WaterAmount:
        if int(amount) == code:
            return amount.name.lower()
    return str(code)


def parse_passes(value: int) -> int:
    """Return a pass count in the range this robot already accepts globally."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError("passes must be an integer from 1 to 4")
    if value < _MIN_PASSES or value > _MAX_PASSES:
        raise ValueError("passes must be an integer from 1 to 4")
    return value


def parse_suction(value: str | int) -> int:
    """Return a fan-speed code. Names match the vacuum fan-speed list."""
    if isinstance(value, bool):
        raise TypeError("suction must be quiet, normal, max, or max_plus")
    if isinstance(value, int):
        code = value
    else:
        key = str(value).strip().lower().replace(" ", "_").replace("+", "_plus")
        if key.replace("-", "").isdecimal():
            code = int(key)
        elif key not in _SUCTION_BY_NAME:
            raise ValueError("suction must be quiet, normal, max, or max_plus")
        else:
            return _SUCTION_BY_NAME[key]
    if code not in _SUCTION_CODES:
        raise ValueError("suction must be quiet, normal, max, or max_plus")
    return code


def parse_water(value: str | int) -> int:
    """Return a map water level. This is not the 0-50 custom water amount."""
    if isinstance(value, bool):
        raise TypeError("water must be low, medium, high, or ultrahigh")
    if isinstance(value, int):
        code = value
    else:
        key = str(value).strip().lower().replace(" ", "_")
        if key.isdecimal():
            code = int(key)
        elif key not in _WATER_BY_NAME:
            raise ValueError("water must be low, medium, high, or ultrahigh")
        else:
            return _WATER_BY_NAME[key]
    if code not in _WATER_CODES:
        raise ValueError("water must be low, medium, high, or ultrahigh")
    return code


def match_known_room(
    room: str | int,
    rooms: list[tuple[int, str]],
    normalize: Any,
) -> tuple[int, str]:
    """Return the room id and name.

    ``normalize`` makes HA's room-name slug comparable to the service argument.
    Raises ``ValueError`` with ``unknown`` or ``ambiguous``.
    """
    if type(room) is int or (isinstance(room, str) and room.isdecimal()):
        room_id = int(room)
        for known_id, name in rooms:
            if known_id == room_id:
                return known_id, name
        raise ValueError("unknown")

    key = normalize(str(room))
    matches = [(known_id, name) for known_id, name in rooms if normalize(name) == key]
    if len(matches) > 1:
        raise ValueError("ambiguous")
    if len(matches) == 1:
        return matches[0]
    raise ValueError("unknown")


def resolve_room_clean_change(
    current: RoomCleanSetting | None,
    *,
    passes: int | None,
    suction: int | None,
    water: int | None,
) -> tuple[int, int, int]:
    """Fill omitted fields from the last map read.

    A room with no stored config must be given all three values. Sending a
    partial ``cleanset`` would replace the other two with values we do not have.
    """
    if passes is None and suction is None and water is None:
        raise ValueError("set at least one of passes, suction, or water")
    if current is None:
        if passes is None or suction is None or water is None:
            raise ValueError(
                "passes, suction, and water are all required until this room's "
                "current settings have been read"
            )
        return passes, suction, water
    resolved = (
        current.passes if passes is None else passes,
        current.suction if suction is None else suction,
        current.water if water is None else water,
    )
    if resolved[1] not in _SUCTION_CODES or resolved[2] not in _WATER_CODES:
        raise ValueError(
            "the stored suction or water is not a known level; set both explicitly"
        )
    return resolved


def cleanset_value(passes: int, suction: int, water: int) -> str:
    """Comma form used by ``setMapSet_V2``, as captured (``1,1,2``)."""
    return f"{int(passes)},{int(suction)},{int(water)}"


class SetRoomCleanSettings(ExecuteCommand):
    """Write one room's passes, suction, and water onto the map."""

    NAME = "setMapSet_V2"

    def __init__(
        self,
        map_id: str,
        room_id: int,
        passes: int,
        suction: int,
        water: int,
    ) -> None:
        """Build a modify request for one room's clean settings."""
        super().__init__(
            {
                "mid": str(map_id),
                "subsets": [
                    {
                        "cleanset": cleanset_value(passes, suction, water),
                        "act": "mod",
                        "type": "ar",
                        "mssid": str(room_id),
                    }
                ],
            }
        )


class T90GetMapSetV2(GetMapSetV2):
    """``getMapSet_V2`` that also publishes per-room clean settings."""

    @classmethod
    def _handle_rooms_subsets(
        cls,
        event_bus: Any,
        data: dict[str, Any],
        subsets: list[list[Any]],
        map_id: str,
    ) -> HandlingResult:
        result = super()._handle_rooms_subsets(event_bus, data, subsets, map_id)
        if result.state != HandlingState.SUCCESS:
            return result
        # Shorter subsets are the legacy list. Their index 7 is not the clean
        # config, and the library asks for getMapSubSet instead.
        if not subsets or len(subsets[0]) not in (10, 11, 12):
            return result

        rooms: list[RoomCleanSetting] = []
        for subset in subsets:
            if len(subset) <= _CLEAN_CONFIG_INDEX:
                continue
            parsed = parse_clean_config(subset[_CLEAN_CONFIG_INDEX])
            if parsed is None:
                _LOGGER.debug(
                    "Room subset %s has no <count>-<speed>-<water> config",
                    subset[0] if subset else "?",
                )
                continue
            passes, suction, water = parsed
            try:
                room_id = int(subset[0])
            except TypeError, ValueError:
                _LOGGER.debug("Room subset id is not an integer: %s", subset[0])
                continue
            rooms.append(
                RoomCleanSetting(
                    room_id=room_id,
                    name=str(subset[1]).strip(),
                    passes=passes,
                    suction=suction,
                    water=water,
                )
            )

        event_bus.notify(RoomCleanSettingsEvent(map_id=str(map_id), rooms=tuple(rooms)))
        return result


def command_accepted(response: dict[str, Any] | None) -> bool:
    """True when deebot-client kept a successful command response."""
    return bool(response) and response.get("ret") == "ok"


def is_t90s(device_class: str | None) -> bool:
    """Return True for the only device class this payload is wired for."""
    return device_class == _T90S_CLASS


__all__ = [
    "RoomCleanSetting",
    "RoomCleanSettingsEvent",
    "SetRoomCleanSettings",
    "T90GetMapSetV2",
    "cleanset_value",
    "command_accepted",
    "is_t90s",
    "match_known_room",
    "parse_clean_config",
    "parse_passes",
    "parse_suction",
    "parse_water",
    "resolve_room_clean_change",
    "suction_name",
    "water_name",
]
