"""Build the same four-car pace challenge on each circuit."""

from dataclasses import replace
from functools import lru_cache
import json
from pathlib import Path
from statistics import median

from simulator.constants import GRAVITY_MPS2
from simulator.models.drivetrain import Drivetrain
from simulator.models.engine import EngineSpec, TuningState
from simulator.models.grip import GripEnvelope
from simulator.models.suspension import ChassisSpec
from simulator.scenarios.acceleration import run_acceleration
from simulator.scenarios.lap import LapResult, run_lap
from simulator.scenarios.race_analysis import analyze_pace
from simulator.scenarios.race_progress import simulate_grid_race
from simulator.track import EXAMPLE_TRACK, Track, TrackPoint, load_track
from simulator.vehicle import EXAMPLE_VEHICLE, VehicleSpec, load_vehicle

DATA = Path(__file__).resolve().parents[3] / "data/f1"
REAL_TRACKS = ("silverstone", "monza", "suzuka")


@lru_cache(maxsize=3)
def recorded_round(slug: str) -> tuple[Track, dict]:
    data = json.loads((DATA / f"{slug}.json").read_text(encoding="utf-8"))
    return Track(data["name"], tuple(TrackPoint(*row) for row in data["points"])), data


def _simulated_profile(lap: LapResult, track: Track, scale: float = 1) -> list[list[float]]:
    if lap.lap_time_s is None:
        return []
    return [
        [round(row.time_s * scale, 4), round(row.distance_m / track.length_m, 7), round(row.speed_mps * 3.6 / scale, 1)]
        for row in lap.samples
    ]


@lru_cache(maxsize=1)
def fictional_round() -> tuple[Track, list[dict]]:
    """Transfer measured relative pace using one generic open-wheel reference."""
    track = load_track(EXAMPLE_TRACK)
    generic = replace(
        load_vehicle(EXAMPLE_VEHICLE),
        mass_kg=800, peak_grip_coefficient=1.9,
        engine=EngineSpec("Generic open-wheel proxy", [(3500, 240), (5000, 390), (8000, 550),
                                                      (11000, 570), (12000, 520)], 12000, 3500),
        drivetrain=Drivetrain((2.8, 2.31, 1.93, 1.64, 1.42, 1.24, 1.10, 0.98), 3.6, 0.94, 0.36),
        launch_rpm=3500, driven_weight_fraction=0.62, drag_coefficient=0.85, frontal_area_m2=1.65,
        chassis=ChassisSpec(3.6, 1.65, 0.30, 0.47),
    )
    tune = TuningState()
    generic_lap = run_lap(generic, tune, track)
    ratios: dict[str, list[float]] = {}
    drivers: dict[str, dict] = {}
    for slug in REAL_TRACKS:
        circuit, benchmark = recorded_round(slug)
        reference = run_lap(generic, tune, circuit).lap_time_s
        if reference is None:
            raise ValueError(f"The open-wheel reference could not complete {circuit.name}.")
        for driver in benchmark["rivals"]:
            code = driver["code"]
            ratios.setdefault(code, []).append(driver["lap_time_s"] / reference)
            drivers[code] = {key: driver[key] for key in ("code", "name", "team", "number")}

    if generic_lap.lap_time_s is None:
        raise ValueError("The open-wheel reference could not complete Switchback GP.")
    rivals = []
    for code, driver in drivers.items():
        factor = median(ratios[code])
        rivals.append({
            **driver,
            "source": "Pace estimate",
            "lap_time_s": round(generic_lap.lap_time_s * factor, 3),
            "profile": _simulated_profile(generic_lap, track, factor),
        })
    return track, rivals


ROUND_IDS = (*REAL_TRACKS, "switchback")


@lru_cache(maxsize=4)
def circuit_data(slug: str) -> tuple[Track, list[dict], dict]:
    if slug == "switchback":
        track, rivals = fictional_round()
        return track, rivals, {}
    track, data = recorded_round(slug)
    rivals = [{**driver, "source": "2025 Q3 telemetry"} for driver in data["rivals"]]
    return track, rivals, {
        "qualifying": data["results_url"],
        "telemetry": data["telemetry_url"],
        "circuit": data["centerline_url"],
    }


def run_round_race(vehicle: VehicleSpec, tune: TuningState, track: Track, lap: LapResult,
                   rivals: list[dict], laps: int, stop_once: bool, *,
                   pit_lap: int | None = None, replay: bool = True,
                   reference_time_s: float | None = None) -> tuple[list[dict], dict]:
    launch = run_acceleration(vehicle, tune, max_time_s=0.25).samples[0].acceleration_mps2
    brake_force, _ = vehicle.brakes.peak_force(
        vehicle.mass_kg * GRAVITY_MPS2, vehicle.peak_grip_coefficient, vehicle.chassis
    )
    own_entry = {
        "code": "YOU", "name": "Our car", "team": vehicle.name, "source": "Simulation",
        "lap_time_s": lap.lap_time_s, "profile": _simulated_profile(lap, track),
    }
    entries = [own_entry, *rivals]
    aero_braking = None
    if vehicle.downforce_coefficient:
        speed_ceiling = vehicle.drivetrain.speed_at_rpm(vehicle.engine.redline_rpm, -1)
        envelope = GripEnvelope(vehicle, speed_ceiling)

        def aero_braking(speed_sq: float) -> float:
            return envelope.brake_decel(speed_sq) + envelope.drag * speed_sq / vehicle.mass_kg

    race = simulate_grid_race(
        track, entries, laps, stop_once, launch, brake_force / vehicle.mass_kg,
        own_pit_lap=pit_lap, record_replay=replay, own_brake_at_speed_sq=aero_braking,
        reference_time_s=reference_time_s,
    )
    return entries, race


def describe_round(slug: str, vehicle: VehicleSpec, tune: TuningState, own: LapResult,
                   entries: list[dict], race: dict) -> dict:
    track, rivals, sources = circuit_data(slug)
    return {
        "id": slug,
        "name": track.name,
        "length_m": track.length_m,
        "map": [[point.x_m, point.y_m, round(point.distance_m / track.length_m, 7)] for point in track.points],
        "phases": [sample.phase for sample in own.samples],
        "sources": sources,
        "entries": entries,
        "race": race,
        "analysis": analyze_pace(vehicle, tune, track, own, rivals),
    }


def race_rounds(vehicle: VehicleSpec, tune: TuningState, laps: int = 5, stop_once: bool = True,
                pit_lap: int | None = None) -> list[dict]:
    rounds = []
    for slug in ROUND_IDS:
        track, rivals, _ = circuit_data(slug)
        own = run_lap(vehicle, tune, track)
        entries, race = run_round_race(vehicle, tune, track, own, rivals, laps, stop_once, pit_lap=pit_lap)
        rounds.append(describe_round(slug, vehicle, tune, own, entries, race))
    return rounds
