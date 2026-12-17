"""Locate lap-time losses and test setup changes in isolation."""

from bisect import bisect_right
from collections import defaultdict
from dataclasses import replace

from simulator.models.engine import TuningState, detonation_risk
from simulator.scenarios.lap import LapResult, run_lap
from simulator.track import Track
from simulator.vehicle import VehicleSpec


def _at(distances: list[float], series: list[float], at: float) -> float:
    i = max(0, min(len(distances) - 2, bisect_right(distances, at) - 1))
    blend = (at - distances[i]) / (distances[i + 1] - distances[i])
    return series[i] + blend * (series[i + 1] - series[i])


def _loss_zones(track: Track, lap: LapResult, benchmark: dict) -> list[dict]:
    own_distance = [row.distance_m for row in lap.samples]
    own_time = [row.time_s for row in lap.samples]
    rival_distance = [row[1] * track.length_m for row in benchmark["profile"]]
    rival_time = [row[0] for row in benchmark["profile"]]
    zones = []
    width = track.length_m / 12
    for i in range(12):
        start, end = i * width, (i + 1) * width
        our_elapsed = _at(own_distance, own_time, end) - _at(own_distance, own_time, start)
        their_elapsed = _at(rival_distance, rival_time, end) - _at(rival_distance, rival_time, start)
        phases: dict[str, float] = defaultdict(float)
        for a, b in zip(lap.samples, lap.samples[1:]):
            lo, hi = max(a.distance_m, start), min(b.distance_m, end)
            if lo >= hi:
                continue
            ours = (b.time_s - a.time_s) * (hi - lo) / (b.distance_m - a.distance_m)
            theirs = _at(rival_distance, rival_time, hi) - _at(rival_distance, rival_time, lo)
            phases[a.phase] += max(0.0, ours - theirs)
        zones.append({
            "start_m": start, "end_m": end, "loss_s": our_elapsed - their_elapsed,
            "phase": max(phases, key=phases.get), "our_s": our_elapsed, "benchmark_s": their_elapsed,
        })
    return sorted((zone for zone in zones if zone["loss_s"] > 0), key=lambda zone: -zone["loss_s"])[:3]


def _tweak_tests(vehicle: VehicleSpec, tune: TuningState, track: Track, baseline: float) -> list[dict]:
    mass = round(vehicle.mass_kg - min(100, vehicle.mass_kg * 0.10), 2)
    grip = round(vehicle.peak_grip_coefficient + 0.10, 3)
    boost = round(tune.boost_psi + 2, 2)
    candidates = [
        ("mass_kg", "Car weight", mass, "kg", replace(vehicle, mass_kg=mass), tune),
        ("grip", "Tire grip", grip, "μ", replace(vehicle, peak_grip_coefficient=grip), tune),
        ("boost_psi", "Boost", boost, "psi", vehicle, replace(tune, boost_psi=boost)),
    ]
    for bias in (-0.05, 0.05):
        value = round(min(1.0, max(0.0, vehicle.brakes.bias_front_fraction + bias)), 4)
        candidates.append(("brake_bias_pct", "Front brake bias", value * 100, "%",
                           replace(vehicle, brakes=replace(vehicle.brakes, bias_front_fraction=value)), tune))
    for gearing in (0.9, 1.1):
        ratio = round(vehicle.drivetrain.final_drive * gearing, 3)
        candidates.append(("final_drive", "Final drive", ratio, "×",
                           replace(vehicle, drivetrain=replace(vehicle.drivetrain, final_drive=ratio)), tune))

    improvements = {}
    for field, label, value, unit, candidate, candidate_tune in candidates:
        result = run_lap(candidate, candidate_tune, track).lap_time_s
        if result is None:
            continue
        gain = baseline - result
        if gain <= 0.005 or field in improvements and gain <= improvements[field]["gain_s"]:
            continue
        improvements[field] = {
            "field": field, "label": label, "value": round(value, 3), "unit": unit, "gain_s": gain,
            "knock_delta_pct": round(100 * (detonation_risk(candidate_tune) - detonation_risk(tune))),
        }
    return sorted(improvements.values(), key=lambda test: -test["gain_s"])


def analyze_pace(vehicle: VehicleSpec, tune: TuningState, track: Track, lap: LapResult, rivals: list[dict]) -> dict:
    rival = min(rivals, key=lambda driver: driver["lap_time_s"])
    comparisons = {
        driver["code"]: {
            "gap_s": lap.lap_time_s - driver["lap_time_s"] if lap.lap_time_s is not None else None,
            "zones": _loss_zones(track, lap, driver) if lap.lap_time_s is not None else [],
        }
        for driver in rivals
    }
    return {
        "reference": rival["code"], "reference_s": rival["lap_time_s"],
        **comparisons[rival["code"]],
        "comparisons": comparisons,
        "tweaks": _tweak_tests(vehicle, tune, track, lap.lap_time_s) if lap.lap_time_s is not None else [],
    }
