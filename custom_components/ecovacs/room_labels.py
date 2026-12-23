"""Draw room names onto the map SVG.

The Ecovacs library draws room shapes and never draws text. The names already
exist on the robot and match the SVG classes r0, r1, ... so the labels are
added here, at the center of each room shape.
"""

from __future__ import annotations

from html import escape
import re

_ROOM_PATH = re.compile(r'<path class="r(\d+)" d="([^"]+)"')
_TOKEN = re.compile(r"[MmLlHhVvZz]|-?\d+(?:\.\d+)?")


def _points(d: str) -> list[tuple[float, float]]:
    tokens = _TOKEN.findall(d)
    points: list[tuple[float, float]] = []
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
            if cmd in ("Z", "z") or i >= len(tokens):
                continue
        if cmd is None:
            break
        if cmd in ("M", "L"):
            x, y = num(), num()
        elif cmd in ("m", "l"):
            x, y = x + num(), y + num()
        elif cmd == "H":
            x = num()
        elif cmd == "h":
            x += num()
        elif cmd == "V":
            y = num()
        elif cmd == "v":
            y += num()
        else:
            break
        points.append((x, y))
    return points


def _center(points: list[tuple[float, float]]) -> tuple[float, float] | None:
    if not points:
        return None
    return (sum(p[0] for p in points) / len(points), sum(p[1] for p in points) / len(points))


def add_room_labels(svg: str, names: dict[int, str]) -> str:
    """Insert one text label per named room. `names` maps room id to label."""
    if not names or "</svg>" not in svg:
        return svg
    centers: dict[int, tuple[float, float]] = {}
    for match in _ROOM_PATH.finditer(svg):
        room_id = int(match.group(1))
        if room_id in centers or room_id not in names:
            continue
        center = _center(_points(match.group(2)))
        if center is not None:
            centers[room_id] = center
    if not centers:
        return svg
    labels = ['<g class="room-names" font-family="sans-serif" font-size="7" text-anchor="middle">']
    for room_id, (x, y) in centers.items():
        label = escape(names[room_id])
        labels.append(
            f'<text fill="#111" paint-order="stroke" stroke="#fff" stroke-width="1.4" '
            f'x="{x:.1f}" y="{y:.1f}">{label}</text>'
        )
    labels.append("</g>")
    return svg.replace("</svg>", "".join(labels) + "</svg>", 1)


_ROBOT_USE = re.compile(r'<use href="#d" x="([^"]+)" y="([^"]+)"\s*/>')


def add_robot_heading(svg: str, angle: int | None) -> str:
    """Draw which way the robot faces.

    The library plots the robot dot and drops the heading. Map Y is flipped,
    so the reported angle is drawn as the opposite rotation. The arrow points
    to the robot's right when the angle is 0, then rotates with it.
    """
    if angle is None:
        return svg

    def repl(match: re.Match[str]) -> str:
        x = float(match.group(1))
        y = float(match.group(2))
        tip_x = x + 7
        return (
            f'<g transform="rotate({-float(angle):.1f} {x:.2f} {y:.2f})">'
            f'<use href="#d" x="{match.group(1)}" y="{match.group(2)}"/>'
            f'<path d="M{tip_x:.2f} {y:.2f} l-5 -2.4 v4.8 z" fill="#fff" '
            f'stroke="#123" stroke-width="0.35"/>'
            f"</g>"
        )

    return _ROBOT_USE.sub(repl, svg, count=1)
