"""The room command actually sent, not a recomputed one."""

import ast
from pathlib import Path
from typing import Any

from deebot_client.commands.json.clean import CleanAction, CleanAreaV2
from deebot_client.models import CleanMode

SOURCE = Path(__file__).parents[1] / "custom_components/ecovacs/t90s_profile.py"


def _command_class():
    # Load only the class; the full profile needs a matching library install.
    node = next(
        n
        for n in ast.parse(SOURCE.read_text()).body
        if isinstance(n, ast.ClassDef) and n.name == "T90CleanArea"
    )
    scope = {"Any": Any, "CleanAction": CleanAction, "CleanAreaV2": CleanAreaV2, "CleanMode": CleanMode}
    exec(compile(ast.Module([node], []), str(SOURCE), "exec"), scope)
    return scope["T90CleanArea"]


def test_sent_payload_marks_each_room() -> None:
    command = _command_class()(CleanMode.SPOT_AREA, [0, 3], 2)

    # _args is what goes on the wire.
    assert command._args["content"] == {"type": "freeClean", "value": "1,0;1,3"}
