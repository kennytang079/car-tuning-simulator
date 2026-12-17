"""Full-throttle launch on level ground with ideal, instantaneous upshifts."""

from dataclasses import dataclass
from math import isfinite

from simulator.constants import GRAVITY_MPS2, MPS_PER_MPH
from simulator.models.aero import downforce_factor, drag_force_factor
from simulator.models.engine import TuningState, boosted_torque_at
from simulator.vehicle import VehicleSpec

QUARTER_MILE_M = 402.336
TOP_SPEED_RUN_S = 120.0


@dataclass(frozen=True)
class AccelerationSample:
    time_s: float
    distance_m: float
    speed_mps: float
    gear: int
    rpm: float
    acceleration_mps2: float
    wheel_force_n: float
    grip_limit_n: float
    drag_force_n: float


@dataclass(frozen=True)
class AccelerationResult:
    zero_to_sixty_s: float | None
    quarter_mile_s: float | None
    quarter_mile_trap_speed_mph: float | None
    peak_longitudinal_g: float
    grip_limited_s: float
    samples: list[AccelerationSample]

    @property
    def peak_speed_mph(self) -> float:
        return max(sample.speed_mps for sample in self.samples) / MPS_PER_MPH


def _gear_output(
    vehicle: VehicleSpec, tune: TuningState, speed_mps: float, gear: int
) -> tuple[float, float]:
    engine = vehicle.engine
    rpm_floor = vehicle.launch_rpm if gear == 0 else engine.idle_rpm
    rpm = max(rpm_floor, vehicle.drivetrain.rpm_at_speed(speed_mps, gear))
    torque = boosted_torque_at(engine, tune, min(rpm, engine.redline_rpm))
    return rpm, vehicle.drivetrain.wheel_force(torque, gear)


def run_acceleration(
    vehicle: VehicleSpec,
    tune: TuningState,
    *,
    dt: float = 0.01,
    max_time_s: float = 60.0,
    stop_at_quarter: bool = True,
) -> AccelerationResult:
    """Advance to the time limit, optionally stopping at the quarter mile."""
    if not isfinite(dt) or dt <= 0 or not isfinite(max_time_s) or max_time_s <= 0:
        raise ValueError("dt and max_time_s must be positive and finite")
    if not isfinite(tune.boost_psi) or tune.boost_psi < 0:
        raise ValueError("boost must be nonnegative and finite")

    last_gear = len(vehicle.drivetrain.gear_ratios) - 1
    redline_rpm = vehicle.engine.redline_rpm
    speed_limit = vehicle.drivetrain.speed_at_rpm(redline_rpm, last_gear)
    weight = vehicle.mass_kg * GRAVITY_MPS2
    grip_factor = vehicle.peak_grip_coefficient * vehicle.driven_weight_fraction
    downforce = downforce_factor(vehicle.downforce_coefficient, vehicle.frontal_area_m2)
    drag_factor = drag_force_factor(vehicle.drag_coefficient, vehicle.frontal_area_m2, vehicle.downforce_coefficient)
    sixty_mps = 60 * MPS_PER_MPH
    gear = 0
    time = distance = speed = peak_g = grip_limited_s = 0.0
    sixty_s = quarter_s = trap_mph = None
    samples: list[AccelerationSample] = []

    while True:
        rpm, wheel_force = _gear_output(vehicle, tune, speed, gear)
        while gear < last_gear:
            next_rpm, next_force = _gear_output(vehicle, tune, speed, gear + 1)
            if rpm < redline_rpm and next_force <= wheel_force:
                break
            gear += 1
            rpm, wheel_force = next_rpm, next_force

        drag = drag_factor * speed**2
        grip_limit = grip_factor * (weight + downforce * speed**2)
        acceleration = (min(wheel_force, grip_limit) - drag) / vehicle.mass_kg
        if speed == speed_limit:
            acceleration = min(0.0, acceleration)
        peak_g = max(peak_g, acceleration / GRAVITY_MPS2)
        samples.append(AccelerationSample(
            time, distance, speed, gear + 1, min(rpm, redline_rpm),
            acceleration, wheel_force, grip_limit, drag,
        ))
        if (stop_at_quarter and quarter_s is not None) or time >= max_time_s:
            break

        step = min(dt, max_time_s - time)
        next_speed = min(speed_limit, max(0.0, speed + acceleration * step))
        next_distance = distance + (speed + next_speed) * 0.5 * step
        if quarter_s is None and next_distance >= QUARTER_MILE_M:
            fraction = (QUARTER_MILE_M - distance) / (next_distance - distance)
            quarter_s = time + fraction * step
            finish_speed = speed + (next_speed - speed) * fraction
            trap_mph = finish_speed / MPS_PER_MPH
            if stop_at_quarter:
                step *= fraction
                next_speed = finish_speed
                next_distance = QUARTER_MILE_M
        if sixty_s is None and speed < sixty_mps <= next_speed:
            fraction = (sixty_mps - speed) / (next_speed - speed)
            sixty_s = time + fraction * step
        if wheel_force > grip_limit and (speed < speed_limit or acceleration < 0):
            grip_limited_s += step
        time, distance, speed = time + step, next_distance, next_speed

    return AccelerationResult(sixty_s, quarter_s, trap_mph, peak_g, grip_limited_s, samples)
