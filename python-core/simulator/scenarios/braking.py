"""Single stop on a level surface with fixed bias and quadratic drag."""

from dataclasses import dataclass
from math import atan, isfinite, log1p, sqrt, tan

from simulator.constants import GRAVITY_MPS2, MPS_PER_MPH
from simulator.models.aero import drag_force_factor
from simulator.models.grip import GripEnvelope
from simulator.vehicle import VehicleSpec


@dataclass(frozen=True)
class BrakingSample:
    time_s: float
    speed_mps: float
    distance_m: float
    deceleration_g: float


@dataclass(frozen=True)
class BrakingResult:
    stopping_time_s: float
    stopping_distance_m: float
    peak_deceleration_g: float
    limit: str
    samples: list[BrakingSample]


def _stop_with_aero(vehicle: VehicleSpec, speed: float) -> BrakingResult:
    envelope = GripEnvelope(vehicle, speed)
    _, limit = vehicle.brakes.peak_force(
        envelope.normal_load(speed**2), vehicle.peak_grip_coefficient, vehicle.chassis,
    )

    def deceleration(speed_mps: float) -> float:
        squared = speed_mps**2
        return envelope.brake_decel(squared) + envelope.drag * squared / vehicle.mass_kg

    peak = deceleration(speed) / GRAVITY_MPS2
    elapsed = distance = 0.0
    samples = [BrakingSample(0, speed, 0, peak)]
    for index in range(1, 121):
        prior = samples[-1].speed_mps
        remaining = speed * (1 - index / 120)
        midpoint = (prior + remaining) / 2
        step = (prior - remaining) / deceleration(midpoint)
        elapsed += step
        distance += midpoint * step
        samples.append(BrakingSample(elapsed, remaining, distance, deceleration(remaining) / GRAVITY_MPS2))
    return BrakingResult(elapsed, distance, peak, limit, samples)


def run_braking(vehicle: VehicleSpec, entry_speed_mph: float = 60) -> BrakingResult:
    if not isfinite(entry_speed_mph) or entry_speed_mph <= 0:
        raise ValueError("Braking entry speed must be positive and finite.")

    speed = entry_speed_mph * MPS_PER_MPH
    if vehicle.downforce_coefficient:
        return _stop_with_aero(vehicle, speed)
    mass = vehicle.mass_kg
    tire_force, limit = vehicle.brakes.peak_force(mass * GRAVITY_MPS2, vehicle.peak_grip_coefficient, vehicle.chassis)
    brake_decel = tire_force / mass
    drag = drag_force_factor(vehicle.drag_coefficient, vehicle.frontal_area_m2) / mass
    # Solve dv/dt = -brake_decel - drag*v². Brake force stays constant
    # because the grip and fixed-bias pressure cap do not vary with speed.
    if drag > 0:
        ratio = sqrt(drag / brake_decel)
        angle = atan(speed * ratio)
        stopping_time = angle / (brake_decel * ratio)
    else:
        stopping_time = speed / brake_decel

    peak_decel_g = (brake_decel + drag * speed**2) / GRAVITY_MPS2
    samples = [BrakingSample(0, speed, 0, peak_decel_g)]
    for i in range(1, 121):
        fraction = i / 120
        time = stopping_time * fraction
        if drag > 0:
            remaining = tan(angle * (1 - fraction)) / ratio
            distance = log1p(drag * (speed - remaining) * (speed + remaining) /
                             (brake_decel + drag * remaining**2)) / (2 * drag)
        else:
            remaining = speed * (1 - fraction)
            distance = time * (speed + remaining) / 2
        samples.append(BrakingSample(time, remaining, distance, (brake_decel + drag * remaining**2) / GRAVITY_MPS2))

    return BrakingResult(stopping_time, samples[-1].distance_m, peak_decel_g, limit, samples)
