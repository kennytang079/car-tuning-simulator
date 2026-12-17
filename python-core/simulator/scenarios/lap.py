"""Flying lap on a closed centerline with forward drive and backward braking passes."""

from bisect import bisect_left
from dataclasses import dataclass
from math import sqrt

from simulator.constants import GRAVITY_MPS2
from simulator.models.engine import TuningState, boosted_torque_at
from simulator.models.grip import GripEnvelope
from simulator.track import Track
from simulator.vehicle import VehicleSpec


@dataclass(frozen=True)
class LapSample:
    distance_m: float
    time_s: float | None
    speed_mps: float
    longitudinal_g: float
    lateral_g: float
    phase: str  # dominant activity on the outgoing interval


@dataclass(frozen=True)
class LapResult:
    lap_time_s: float | None
    sector_times_s: tuple[float, ...]
    samples: tuple[LapSample, ...]

    @property
    def peak_speed_mps(self) -> float:
        return max(sample.speed_mps for sample in self.samples)


def _drive_force(vehicle: VehicleSpec, tune: TuningState, speed_mps: float) -> float:
    drive = vehicle.drivetrain
    engine = vehicle.engine
    forces = []
    for gear in range(len(drive.gear_ratios)):
        rpm = max(engine.idle_rpm, drive.rpm_at_speed(speed_mps, gear))
        if rpm <= engine.redline_rpm * (1 + 1e-12):
            force = drive.wheel_force(boosted_torque_at(engine, tune, min(rpm, engine.redline_rpm)), gear)
            forces.append(force)
    return max(forces, default=0.0)


def _grip_remaining(speed_sq: float, curvature: float, lateral_limit: float) -> float:
    fraction = min(1.0, speed_sq * abs(curvature) / lateral_limit)
    return sqrt(1 - fraction**2)


def _braking_entry(entry: float, exit: float, step: float, curvature: float,
                   grip: GripEnvelope, drag_decel: float) -> float:
    """Bound entry speed squared using the near end's lateral demand and exit drag."""
    if entry <= exit:
        return entry
    available = exit + 2 * step * drag_decel * exit
    brake_decel = grip.brake_decel(exit)
    if not curvature:
        return min(entry, available + 2 * step * brake_decel)

    def permitted(candidate: float) -> bool:
        return candidate <= available + 2 * step * brake_decel * _grip_remaining(
            candidate, curvature, grip.lateral_accel(candidate)
        )

    if permitted(entry):
        return entry
    lower, upper = exit, entry
    for _ in range(24):
        candidate = (lower + upper) / 2
        if permitted(candidate):
            lower = candidate
        else:
            upper = candidate
    return lower


def _unrunnable(track: Track) -> LapResult:
    return LapResult(None, (), tuple(
        LapSample(point.distance_m, None, 0, 0, 0, "coasting") for point in track.points
    ))


def run_lap(vehicle: VehicleSpec, tune: TuningState, track: Track) -> LapResult:
    """Solve a periodic speed profile so the finish speed equals the start speed."""
    if not any(torque > 0 for _, torque in vehicle.engine.torque_curve_nm):
        return _unrunnable(track)

    points = track.points[:-1]
    steps = [b.distance_m - a.distance_m for a, b in zip(track.points, track.points[1:])]
    gearing_speed = vehicle.drivetrain.speed_at_rpm(vehicle.engine.redline_rpm, -1)
    grip = GripEnvelope(vehicle, gearing_speed)
    if grip.lateral_accel(0) <= 0:
        return _unrunnable(track)
    drag = grip.drag
    drag_decel = drag / vehicle.mass_kg
    speeds_sq = []
    for i, point in enumerate(points):
        curvature = max(abs(point.curvature_per_m), abs(points[i - 1].curvature_per_m))
        speeds_sq.append(grip.corner_speed_sq(curvature))

    indices = range(len(points))
    for _ in range(32):
        maximum_change = 0.0
        for i in reversed(indices):
            following = (i + 1) % len(points)
            entry = _braking_entry(
                speeds_sq[i], speeds_sq[following], steps[i], points[i].curvature_per_m,
                grip, drag_decel,
            )
            maximum_change = max(maximum_change, speeds_sq[i] - entry)
            speeds_sq[i] = entry

        for i in indices:
            following = (i + 1) % len(points)
            speed_sq = speeds_sq[i]
            fraction = _grip_remaining(speed_sq, points[i].curvature_per_m, grip.lateral_accel(speed_sq))
            drive = min(grip.drive_force(speed_sq) * fraction, _drive_force(vehicle, tune, sqrt(speed_sq)))
            next_speed_sq = max(0, speed_sq + 2 * steps[i] * (drive - drag * speed_sq) / vehicle.mass_kg)
            if next_speed_sq < speeds_sq[following]:
                maximum_change = max(maximum_change, speeds_sq[following] - next_speed_sq)
                speeds_sq[following] = next_speed_sq
        if maximum_change < 1e-6:
            break
    else:
        return _unrunnable(track)

    samples = []
    elapsed = 0.0
    for i, point in enumerate(points):
        following = (i + 1) % len(points)
        speed = sqrt(speeds_sq[i])
        speed_sum = speed + sqrt(speeds_sq[following])
        if speed_sum <= 0:
            return _unrunnable(track)
        longitudinal = (speeds_sq[following] - speeds_sq[i]) / (2 * steps[i])
        lateral = speeds_sq[i] * point.curvature_per_m
        tire_decel = longitudinal + drag_decel * speeds_sq[i]
        if tire_decel < -0.035 * GRAVITY_MPS2:
            phase = "braking"
        elif abs(lateral) > 0.2 * GRAVITY_MPS2:
            phase = "cornering"
        elif longitudinal > 0.035 * GRAVITY_MPS2:
            phase = "accelerating"
        else:
            phase = "coasting"
        samples.append(LapSample(point.distance_m, elapsed, speed, longitudinal / GRAVITY_MPS2,
                                 lateral / GRAVITY_MPS2, phase))
        elapsed += 2 * steps[i] / speed_sum

    first = samples[0]
    samples.append(LapSample(track.length_m, elapsed, first.speed_mps, first.longitudinal_g, first.lateral_g, first.phase))
    distances = [sample.distance_m for sample in samples]
    sector_ends = [0.0]
    for boundary in track.sector_boundaries_m[1:-1]:
        i = bisect_left(distances, boundary)
        before, after = samples[i - 1], samples[i]
        fraction = (boundary - before.distance_m) / (after.distance_m - before.distance_m)
        sector_ends.append(before.time_s + fraction * (after.time_s - before.time_s))
    sector_ends.append(elapsed)
    sectors = tuple(end - start for start, end in zip(sector_ends, sector_ends[1:]))
    return LapResult(elapsed, sectors, tuple(samples))
