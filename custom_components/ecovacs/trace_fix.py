"""Rewrite the cleaning trace so impossible jumps are not drawn as lines.

The T90S sends classic onMapTrace points, not onMapTrace_V2. The library
draws every connected point as a line. A few points in each page belong to
another short track and are hundreds of units away, which slashes the map.
Real sweep steps on this robot are about 10 units. Anything longer is a break.
"""

from __future__ import annotations

import re

_TRACE_PATH = re.compile(
    r'(<path d=")([^"]+)(" fill="none" stroke="#fff"[^>]*transform="scale\(0\.2-0\.2\)"\s*/>)'
)
_TOKEN = re.compile(r"[MmLlHhVvZz]|-?\d+(?:\.\d+)?")
# Raw trace units, before the 0.2 scale. Normal steps are ~10.
_MAX_STEP = 40.0


def _rewrite_d(d: str) -> str:
    tokens = _TOKEN.findall(d)
    if not tokens:
        return d
    out: list[str] = []
    i = 0
    cmd: str | None = None
    x = y = 0.0

    def num() -> float:
        nonlocal i
        value = float(tokens[i])
        i += 1
        return value

    while i < len(tokens):
        token = tokens[i]
        if token.isalpha():
            cmd = token
            i += 1
            if cmd in ("Z", "z"):
                out.append(cmd)
                continue
            if i >= len(tokens):
                break
        if cmd is None:
            break
        if cmd in ("M", "L"):
            nx, ny = num(), num()
        elif cmd in ("m", "l"):
            nx, ny = x + num(), y + num()
        elif cmd == "H":
            nx, ny = num(), y
        elif cmd == "h":
            nx, ny = x + num(), y
        elif cmd == "V":
            nx, ny = x, num()
        elif cmd == "v":
            nx, ny = x, y + num()
        else:
            break
        dist = ((nx - x) ** 2 + (ny - y) ** 2) ** 0.5
        draw_move = cmd in ("M", "m") or dist > _MAX_STEP
        if draw_move:
            out.append(f"M{nx:g} {ny:g}")
        else:
            dx, dy = nx - x, ny - y
            if dy == 0:
                out.append(f"h{dx:g}")
            elif dx == 0:
                out.append(f"v{dy:g}")
            else:
                out.append(f"l{dx:g} {dy:g}")
        x, y = nx, ny
    return "".join(out)


def fix_trace_svg(svg: str) -> str:
    """Break trace segments that cannot be a real robot step."""

    def repl(match: re.Match[str]) -> str:
        return match.group(1) + _rewrite_d(match.group(2)) + match.group(3)

    return _TRACE_PATH.sub(repl, svg, count=1)
