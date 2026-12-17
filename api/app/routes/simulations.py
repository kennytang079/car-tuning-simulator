"""Convert editable dashboard inputs to the existing simulator models."""

from dataclasses import replace
from math import tau
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, model_validator

from simulator.constants import GRAVITY_MPS2, MPS_PER_MPH
from simulator.models.aero import downforce_factor, effective_drag_coefficient
from simulator.models.drivetrain import Drivetrain
from simulator.models.engine import EngineSpec, TuningState, boosted_torque_at
from simulator.risk.scoring import build_risk_report
from simulator.scenarios.acceleration import (
    TOP_SPEED_RUN_S,
    AccelerationResult,
    AccelerationSample,
    run_acceleration,
)
from simulator.scenarios.braking import run_braking
from simulator.scenarios.auto_tune import TuneLimits, tune_all_rounds
from simulator.scenarios.cornering import GRIP_REFERENCE_MPH, run_cornering
from simulator.scenarios.lap import run_lap
from simulator.scenarios.race import race_rounds
from simulator.track import EXAMPLE_TRACK, load_track
from simulator.vehicle import EXAMPLE_VEHICLE, load_vehicle

router = APIRouter()
Positive = Annotated[FiniteFloat, Field(gt=0)]
Fraction = Annotated[FiniteFloat, Field(gt=0, le=1)]
Nonnegative = Annotated[FiniteFloat, Field(ge=0)]


class SimulationInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mass_kg: Positive
    boost_psi: Nonnegative
    afr: Positive
    timing_deg: FiniteFloat
    grip: Positive
    brake_bias_pct: Annotated[FiniteFloat, Field(ge=0, le=100)] | None = None
    brake_entry_mph: Annotated[FiniteFloat, Field(ge=1, le=300)] = 60
    corner_radius_m: Annotated[FiniteFloat, Field(ge=5, le=500)] = 65
    final_drive: Positive
    drag_coefficient: Nonnegative
    downforce_coefficient: Annotated[FiniteFloat, Field(ge=0, le=6)] = 0
    frontal_area_m2: Positive
    driven_weight_fraction: Fraction
    drivetrain_efficiency: Fraction
    wheel_radius_m: Positive
    launch_rpm: Positive
    redline_rpm: Positive
    gear_ratios: Annotated[list[Positive], Field(min_length=1, max_length=12)]
    torque_curve_nm: Annotated[list[tuple[Nonnegative, Nonnegative]], Field(min_length=2, max_length=100)]

    @model_validator(mode="after")
    def check_curve_order(self):
        if any(a[0] >= b[0] for a, b in zip(self.torque_curve_nm, self.torque_curve_nm[1:])):
            raise ValueError("Torque curve RPM points must be strictly increasing.")
        return self


@router.get("/vehicle-preset")
def vehicle_preset() -> dict:
    vehicle = load_vehicle(EXAMPLE_VEHICLE)
    drive = vehicle.drivetrain
    return {
        "name": vehicle.name,
        "engine_name": vehicle.engine.name,
        "inputs": SimulationInput(
            mass_kg=vehicle.mass_kg, boost_psi=4, afr=12.5, timing_deg=0,
            grip=vehicle.peak_grip_coefficient, final_drive=drive.final_drive,
            brake_bias_pct=vehicle.brakes.bias_front_fraction * 100,
            drag_coefficient=vehicle.drag_coefficient, frontal_area_m2=vehicle.frontal_area_m2,
            downforce_coefficient=vehicle.downforce_coefficient,
            driven_weight_fraction=vehicle.driven_weight_fraction,
            drivetrain_efficiency=drive.drivetrain_efficiency, wheel_radius_m=drive.wheel_radius_m,
            launch_rpm=vehicle.launch_rpm, redline_rpm=vehicle.engine.redline_rpm,
            gear_ratios=list(drive.gear_ratios), torque_curve_nm=vehicle.engine.torque_curve_nm,
        ),
    }


def sample_trace(result: AccelerationResult, stride: int) -> list[dict]:
    def grip_limited(sample: AccelerationSample) -> bool:
        return sample.wheel_force_n > sample.grip_limit_n

    samples = result.samples
    # Keep both sides of each shift and grip transition in the chart data.
    indexes = set(range(0, len(samples), stride))
    indexes.add(len(samples) - 1)
    for i, (prior, sample) in enumerate(zip(samples, samples[1:])):
        if sample.gear != prior.gear or grip_limited(sample) != grip_limited(prior):
            indexes.update((i, i + 1))
    return [
        {
            "time": round(sample.time_s, 4),
            "speed": round(sample.speed_mps / MPS_PER_MPH, 4),
            "accel": round(sample.acceleration_mps2 / GRAVITY_MPS2, 5),
            "gear": sample.gear,
            "rpm": round(sample.rpm),
        }
        for i in sorted(indexes)
        for sample in [samples[i]]
    ]


def read_setup(inputs: SimulationInput):
    preset = load_vehicle(EXAMPLE_VEHICLE)
    tune = TuningState(inputs.boost_psi, inputs.afr, inputs.timing_deg)
    drivetrain = Drivetrain(
        tuple(inputs.gear_ratios), inputs.final_drive, inputs.drivetrain_efficiency, inputs.wheel_radius_m
    )
    engine = EngineSpec(preset.engine.name, inputs.torque_curve_nm, inputs.redline_rpm, preset.engine.idle_rpm)
    brakes = preset.brakes
    if inputs.brake_bias_pct is not None:
        brakes = replace(brakes, bias_front_fraction=inputs.brake_bias_pct / 100)
    vehicle = replace(
        preset,
        mass_kg=inputs.mass_kg, engine=engine, drivetrain=drivetrain, launch_rpm=inputs.launch_rpm,
        driven_weight_fraction=inputs.driven_weight_fraction, peak_grip_coefficient=inputs.grip,
        drag_coefficient=inputs.drag_coefficient, frontal_area_m2=inputs.frontal_area_m2,
        downforce_coefficient=inputs.downforce_coefficient,
        brakes=brakes,
    )
    return vehicle, tune


class RaceInput(SimulationInput):
    race_laps: Annotated[int, Field(ge=1, le=10)] = 5
    pit_strategy: Literal["one-stop", "no-stop"] = "one-stop"
    pit_lap: Annotated[int, Field(ge=1, le=9)] | None = None

    @model_validator(mode="after")
    def check_pit_lap(self):
        if self.pit_strategy == "one-stop" and self.pit_lap is not None and self.pit_lap >= self.race_laps:
            raise ValueError("Pit lap must be before the last lap.")
        return self


class AutoTuneInput(RaceInput):
    min_mass_kg: Annotated[FiniteFloat, Field(ge=100, le=10_000)] = 1050
    max_grip: Annotated[FiniteFloat, Field(gt=0, le=5)] = 1.65
    max_boost_psi: Annotated[FiniteFloat, Field(ge=0, le=100)] = 14
    max_downforce: Annotated[FiniteFloat, Field(ge=0, le=6)] = 3


@router.post("/race")
def race(inputs: RaceInput) -> dict:
    try:
        vehicle, tune = read_setup(inputs)
        return {"laps": inputs.race_laps, "rounds": race_rounds(
            vehicle, tune, inputs.race_laps, inputs.pit_strategy == "one-stop", inputs.pit_lap,
        )}
    except FileNotFoundError as error:
        raise HTTPException(status_code=503, detail="The local Formula 1 benchmark data is missing.") from error
    except (ValueError, OverflowError) as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.post("/auto-tune")
def auto_tune(inputs: AutoTuneInput) -> dict:
    try:
        vehicle, tune = read_setup(inputs)
        return tune_all_rounds(
            vehicle, tune, inputs.race_laps, inputs.pit_strategy == "one-stop", inputs.pit_lap,
            TuneLimits(inputs.min_mass_kg, inputs.max_grip, inputs.max_boost_psi, inputs.max_downforce),
        )
    except FileNotFoundError as error:
        raise HTTPException(status_code=503, detail="The local Formula 1 benchmark data is missing.") from error
    except (ValueError, OverflowError) as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.post("/simulate")
def simulate(inputs: SimulationInput) -> dict:
    try:
        vehicle, tune = read_setup(inputs)
        quarter = run_acceleration(vehicle, tune)
        extended = run_acceleration(vehicle, tune, max_time_s=TOP_SPEED_RUN_S, stop_at_quarter=False)
        braking = run_braking(vehicle, inputs.brake_entry_mph)
        cornering = run_cornering(vehicle, inputs.corner_radius_m)
        track = load_track(EXAMPLE_TRACK)
        lap = run_lap(vehicle, tune, track)
    except (ValueError, OverflowError) as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

    engine, drivetrain = vehicle.engine, vehicle.drivetrain
    # Include every curve knot so the chart preserves changes in torque slope.
    rpm_range = engine.redline_rpm - engine.idle_rpm
    points = {engine.idle_rpm + rpm_range * i / 80 for i in range(81)}
    points.update(rpm for rpm, _ in engine.torque_curve_nm if engine.idle_rpm < rpm < engine.redline_rpm)
    curve = []
    for rpm in sorted(points):
        torque = boosted_torque_at(engine, tune, rpm)
        curve.append({"rpm": rpm, "torque": torque, "power": torque * rpm * tau / 60_000})

    report = build_risk_report(tune)
    return {
        "metrics": {
            "zero_to_sixty_s": quarter.zero_to_sixty_s,
            "quarter_mile_s": quarter.quarter_mile_s,
            "quarter_mile_finish_mph": quarter.quarter_mile_trap_speed_mph,
            "top_speed_mph": extended.peak_speed_mph,
            "redline_speed_mph": drivetrain.speed_at_rpm(engine.redline_rpm, -1) / MPS_PER_MPH,
            "peak_g": extended.peak_longitudinal_g,
            "knock_severity": report.overall_severity,
            "stopping_distance_m": braking.stopping_distance_m,
            "stopping_time_s": braking.stopping_time_s,
            "peak_braking_g": braking.peak_deceleration_g,
            "brake_limit": braking.limit,
            "corner_speed_mph": cornering.max_speed_mps / MPS_PER_MPH,
            "lateral_g": cornering.lateral_g,
            "grip_reference_mph": GRIP_REFERENCE_MPH,
            "corner_grip_use_pct": next(row.grip_use_pct for row in cornering.samples if row.radius_m == inputs.corner_radius_m),
            "effective_drag_coefficient": effective_drag_coefficient(vehicle.drag_coefficient, vehicle.downforce_coefficient),
            "downforce_at_120_mph_n": downforce_factor(
                vehicle.downforce_coefficient, vehicle.frontal_area_m2
            ) * (120 * MPS_PER_MPH)**2,
            "peak_torque_nm": max(row["torque"] for row in curve),
            "peak_power_kw": max(row["power"] for row in curve),
            "lap_time_s": lap.lap_time_s,
            "lap_peak_mph": lap.peak_speed_mps / MPS_PER_MPH if lap.lap_time_s is not None else None,
            "lap_sector_times_s": lap.sector_times_s,
        },
        "quarter": sample_trace(quarter, 5),
        "extended": sample_trace(extended, 25),
        "engine": curve,
        "braking": [
            {"time": row.time_s, "speed": row.speed_mps / MPS_PER_MPH, "distance": row.distance_m,
             "accel": -row.deceleration_g}
            for row in braking.samples
        ],
        "cornering": [
            {"radius": row.radius_m, "speed": row.speed_mps / MPS_PER_MPH, "grip_use": row.grip_use_pct}
            for row in cornering.samples
        ],
        "track": {
            "name": track.name,
            "length_m": track.length_m,
            "sector_boundaries_m": track.sector_boundaries_m,
            "map": [[round(point.x_m, 2), round(point.y_m, 2)] for point in track.points],
        },
        "lap": [
            {
                "distance": round(row.distance_m, 3),
                "time": round(row.time_s, 4) if row.time_s is not None else None,
                "speed": round(row.speed_mps / MPS_PER_MPH, 3),
                "accel": round(row.longitudinal_g, 4),
                "lateral": round(row.lateral_g, 4),
                "phase": row.phase,
                "turn": point.turn,
            }
            for row, point in zip(lap.samples, track.points)
        ],
    }
