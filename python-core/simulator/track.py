"""Build a closed centerline from straight tangents and circular turns."""

from dataclasses import dataclass
from math import atan2, ceil, cos, hypot, isfinite, sin, tan
from pathlib import Path

import yaml

EXAMPLE_TRACK = Path(__file__).resolve().parents[2] / "data/tracks/switchback_gp.yaml"
Point = tuple[float, float]


@dataclass(frozen=True)
class TrackPoint:
    x_m: float
    y_m: float
    distance_m: float
    curvature_per_m: float  # outgoing interval
    turn: int | None = None


@dataclass(frozen=True)
class Track:
    name: str
    points: tuple[TrackPoint, ...]

    @property
    def length_m(self) -> float:
        return self.points[-1].distance_m

    @property
    def sector_boundaries_m(self) -> tuple[float, ...]:
        return tuple(self.length_m * i / 3 for i in range(4))


@dataclass(frozen=True)
class Turn:
    entry: Point
    exit: Point
    center: Point
    sweep_rad: float
    radius_m: float
    setback_m: float


def _turn(previous: Point, vertex: Point, following: Point, radius: float) -> Turn:
    ux, uy = vertex[0] - previous[0], vertex[1] - previous[1]
    vx, vy = following[0] - vertex[0], following[1] - vertex[1]
    if not hypot(ux, uy) or not hypot(vx, vy):
        raise ValueError("Consecutive track waypoints must be distinct.")
    angle = atan2(ux * vy - uy * vx, ux * vx + uy * vy)
    if abs(angle) < 1e-10:
        return Turn(vertex, vertex, vertex, 0, 0, 0)
    if abs(angle) >= 3.14159 or radius <= 0:
        raise ValueError("Each track turn needs a positive radius and two different tangents.")
    ux, uy = ux / hypot(ux, uy), uy / hypot(ux, uy)
    vx, vy = vx / hypot(vx, vy), vy / hypot(vx, vy)
    setback = radius * tan(abs(angle) / 2)
    entry = vertex[0] - setback * ux, vertex[1] - setback * uy
    exit = vertex[0] + setback * vx, vertex[1] + setback * vy
    signed_radius = radius if angle > 0 else -radius
    center = entry[0] - uy * signed_radius, entry[1] + ux * signed_radius
    return Turn(entry, exit, center, angle, radius, setback)


def load_track(path: Path, step_m: float = 5) -> Track:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    waypoints = [tuple(row) for row in data["waypoints"]]
    if not isfinite(step_m) or step_m <= 0:
        raise ValueError("Track sample spacing must be positive and finite.")
    if len(waypoints) < 4 or any(
        len(row) != 3 or not all(isfinite(v) for v in row) or row[2] < 0 for row in waypoints
    ):
        raise ValueError("The circuit requires at least four finite waypoints and nonnegative turn radii.")

    vertices = [(x, y) for x, y, _ in waypoints]
    turns = [
        _turn(vertices[i - 1], vertex, vertices[(i + 1) % len(vertices)], waypoints[i][2])
        for i, vertex in enumerate(vertices)
    ]
    sections: list[TrackPoint] = []
    distance = 0.0
    for i, current in enumerate(turns):
        following_index = (i + 1) % len(turns)
        following = turns[following_index]
        x, y = current.exit
        dx, dy = following.entry[0] - x, following.entry[1] - y
        straight = hypot(dx, dy)
        original_edge = hypot(vertices[following_index][0] - vertices[i][0], vertices[following_index][1] - vertices[i][1])
        if current.setback_m + following.setback_m >= original_edge:
            raise ValueError("Adjacent turns overlap. Reduce their radii or extend the connecting straight.")
        count = ceil(straight / step_m)
        for j in range(count):
            f = j / count
            sections.append(TrackPoint(x + f * dx, y + f * dy, distance + f * straight, 0))
        distance += straight
        if following.radius_m:
            cx, cy = following.center
            initial = atan2(following.entry[1] - cy, following.entry[0] - cx)
            arc = following.radius_m * abs(following.sweep_rad)
            curvature = following.sweep_rad / arc
            count = ceil(arc / step_m)
            for j in range(count):
                f = j / count
                angle = initial + f * following.sweep_rad
                sections.append(TrackPoint(
                    cx + cos(angle) * following.radius_m, cy + sin(angle) * following.radius_m,
                    distance + f * arc, curvature, following_index,
                ))
            distance += arc

    first = sections[0]
    sections.append(TrackPoint(first.x_m, first.y_m, distance, first.curvature_per_m, first.turn))
    return Track(data["name"], tuple(sections))
