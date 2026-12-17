"""Steady-state, constant-radius cornering with load-sensitive tire grip."""

from dataclasses import dataclass
from math import isfinite, sqrt

from simulator.constants import GRAVITY_MPS2, MPS_PER_MPH
from simulator.models.grip import GripEnvelope
from simulator.models.tires import peak_lateral_force
from simulator.vehicle import VehicleSpec

GRIP_REFERENCE_MPH = 60.0


@dataclass(frozen=True)
class CorneringSample:
    radius_m: float
    speed_mps: float
    grip_use_pct: float


@dataclass(frozen=True)
class CorneringResult:
    max_speed_mps: float
    lateral_g: float
    samples: list[CorneringSample]


def lateral_acceleration_limit(vehicle: VehicleSpec) -> float:
    """Return the zero-speed lateral acceleration limit in m/s²."""
    return peak_lateral_force(
        vehicle.mass_kg * GRAVITY_MPS2, vehicle.peak_grip_coefficient, vehicle.chassis
    ) / vehicle.mass_kg


def run_cornering(vehicle: VehicleSpec, radius_m: float = 65) -> CorneringResult:
    if not isfinite(radius_m) or radius_m <= 0:
        raise ValueError("Corner radius must be positive and finite.")

    lateral_accel = lateral_acceleration_limit(vehicle)
    lower, upper = min(20.0, radius_m), max(160.0, radius_m)
    radii = {lower + (upper - lower) * i / 120 for i in range(121)}
    radii.add(radius_m)
    reference_speed = GRIP_REFERENCE_MPH * MPS_PER_MPH
    if vehicle.downforce_coefficient:
        max_speed = vehicle.drivetrain.speed_at_rpm(vehicle.engine.redline_rpm, -1)
        grip = GripEnvelope(vehicle, max(max_speed, reference_speed))

        def sample(radius: float) -> CorneringSample:
            speed = min(max_speed, sqrt(grip.corner_speed_sq(1 / radius)))
            demand = 100 * reference_speed**2 / (radius * grip.lateral_accel(reference_speed**2))
            return CorneringSample(radius, speed, demand)

        selected = sample(radius_m)
        return CorneringResult(selected.speed_mps, selected.speed_mps**2 / radius_m / GRAVITY_MPS2,
                               [sample(radius) for radius in sorted(radii)])
    samples = [
        CorneringSample(radius, sqrt(lateral_accel * radius), 100 * reference_speed**2 / (radius * lateral_accel))
        for radius in sorted(radii)
    ]
    return CorneringResult(sqrt(lateral_accel * radius_m), lateral_accel / GRAVITY_MPS2, samples)
