"""Fixed front/rear brake bias with a pressure limit at first axle saturation."""

from dataclasses import dataclass
from math import isfinite

from simulator.models.suspension import ChassisSpec
from simulator.models.tires import peak_tire_force


@dataclass(frozen=True)
class BrakeSpec:
    bias_front_fraction: float = 0.62
    max_force_n: float = 18_000.0

    def __post_init__(self) -> None:
        if not 0 <= self.bias_front_fraction <= 1:
            raise ValueError("Front brake bias must be between 0% and 100%.")
        if not isfinite(self.max_force_n) or self.max_force_n <= 0:
            raise ValueError("Brake force capacity must be positive and finite.")

    def peak_force(self, weight_n: float, grip: float, chassis: ChassisSpec) -> tuple[float, str]:
        """Find the highest total brake force that respects both axle limits."""
        def reserves(force: float) -> tuple[float, float]:
            front_load, rear_load = chassis.longitudinal_axle_loads(weight_n, force)
            front = 2 * peak_tire_force(front_load / 2, grip) - force * self.bias_front_fraction
            rear = 2 * peak_tire_force(rear_load / 2, grip) - force * (1 - self.bias_front_fraction)
            return front, rear

        lift_force = weight_n * (1 - chassis.front_weight_fraction) * chassis.wheelbase_m / chassis.cg_height_m
        low, high = 0.0, min(self.max_force_n, lift_force)
        if min(reserves(high)) >= 0:
            return high, "Brake hardware" if self.max_force_n <= lift_force else "Rear wheel lift"
        for _ in range(48):
            force = (low + high) / 2
            if min(reserves(force)) >= 0:
                low = force
            else:
                high = force
        front_margin, rear_margin = reserves(low)
        return low, "Front tire grip" if front_margin <= rear_margin else "Rear tire grip"
