"""Quasi-static load transfer from chassis geometry."""

from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class ChassisSpec:
    wheelbase_m: float = 2.60
    track_width_m: float = 1.58
    cg_height_m: float = 0.50
    front_weight_fraction: float = 0.52

    def __post_init__(self) -> None:
        if not all(isfinite(value) and value > 0 for value in (
            self.wheelbase_m, self.track_width_m, self.cg_height_m
        )):
            raise ValueError("Wheelbase, track width, and CG height must be positive and finite.")
        if not 0 < self.front_weight_fraction < 1:
            raise ValueError("Static front weight fraction must be between zero and one.")

    def longitudinal_axle_loads(self, weight_n: float, brake_force_n: float) -> tuple[float, float]:
        transfer = brake_force_n * self.cg_height_m / self.wheelbase_m
        front = min(weight_n, weight_n * self.front_weight_fraction + transfer)
        return front, weight_n - front

    def lateral_side_loads(self, weight_n: float, lateral_force_n: float) -> tuple[float, float]:
        transfer = lateral_force_n * self.cg_height_m / self.track_width_m
        outside = min(weight_n, weight_n / 2 + transfer)
        return weight_n - outside, outside
