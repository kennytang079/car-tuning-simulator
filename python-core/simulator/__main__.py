"""
CLI entry point.

Usage:
    python -m simulator engine --boost 8 --afr 12.5 --timing 5

    python -m simulator acceleration --boost 8 --afr 12.5 --trace run.csv
"""

from __future__ import annotations

import argparse
import csv
from dataclasses import astuple, fields, replace
from math import isfinite, tau
from pathlib import Path

from simulator.models.engine import TuningState, boosted_torque_at, engine
from simulator.risk.scoring import build_risk_report
from simulator.scenarios.acceleration import (
    MPS_PER_MPH,
    TOP_SPEED_RUN_S,
    AccelerationSample,
    run_acceleration,
)
from simulator.vehicle import EXAMPLE_VEHICLE, load_vehicle


def read_tune(args: argparse.Namespace) -> TuningState:
    tune = TuningState(
        boost_psi=args.boost,
        afr=args.afr,
        ignition_timing_advance_deg=args.timing,
    )
    if not all(isfinite(value) for value in astuple(tune)):
        raise ValueError("boost, AFR, and timing must be finite")
    if tune.boost_psi < 0 or tune.afr <= 0:
        raise ValueError("boost must be nonnegative and AFR must be positive")
    return tune


def print_tune(tune: TuningState) -> None:
    print(f"Tune: boost={tune.boost_psi} psi, AFR={tune.afr}, "
          f"timing={tune.ignition_timing_advance_deg} deg\n")


def cmd_engine(args: argparse.Namespace) -> None:
    tune = read_tune(args)
    spec = load_vehicle(args.vehicle).engine if args.vehicle is not None else engine
    print(f"Engine: {spec.name}")
    print_tune(tune)

    print(f"{'RPM':>6} {'Torque (Nm)':>14} {'Power (kW)':>12}")
    for rpm, _ in spec.torque_curve_nm:
        torque = boosted_torque_at(spec, tune, rpm)
        power_kw = torque * rpm * tau / 60_000
        print(f"{rpm:>6.0f} {torque:>14.1f} {power_kw:>12.1f}")

    print_risk(tune)


def print_risk(tune: TuningState) -> None:
    report = build_risk_report(tune)
    print("\nRisk report:")
    if not report.items:
        print("  No significant risks flagged.")
    for item in report.items:
        print(f"  [{item.subsystem}] severity={item.severity:.0%}")
        print(f"    {item.description}")
        print(f"    Suggestion: {item.suggestion}")
    print(f"\nOverall severity: {report.overall_severity:.0%}")


def cmd_acceleration(args: argparse.Namespace) -> None:
    tune = read_tune(args)
    vehicle = load_vehicle(args.vehicle)
    if args.grip is not None:
        vehicle = replace(vehicle, peak_grip_coefficient=args.grip)
    if args.final_drive is not None:
        vehicle = replace(vehicle, drivetrain=replace(vehicle.drivetrain, final_drive=args.final_drive))
    if args.top_speed:
        result = run_acceleration(vehicle, tune, max_time_s=TOP_SPEED_RUN_S, stop_at_quarter=False)
    else:
        result = run_acceleration(vehicle, tune)

    if args.trace is not None:
        with args.trace.open("w", encoding="utf-8", newline="") as trace:
            writer = csv.writer(trace)
            writer.writerow(field.name for field in fields(AccelerationSample))
            writer.writerows(astuple(sample) for sample in result.samples)

    print(f"Vehicle: {vehicle.name}")
    print_tune(tune)
    print(f"Grip coefficient: {vehicle.peak_grip_coefficient:g}")
    print(f"Final drive: {vehicle.drivetrain.final_drive:g}")
    print(f"0–60 mph: {format_metric(result.zero_to_sixty_s, 's')}")
    print(f"Quarter mile: {format_metric(result.quarter_mile_s, 's')}")
    print(f"Quarter-mile finish speed: {format_metric(result.quarter_mile_trap_speed_mph, 'mph')}")
    if args.top_speed:
        redline_speed = vehicle.drivetrain.speed_at_rpm(vehicle.engine.redline_rpm, -1) / MPS_PER_MPH
        print(f"Peak speed over {TOP_SPEED_RUN_S:g} s: {result.peak_speed_mph:.2f} mph")
        print(f"Top-gear redline ceiling: {redline_speed:.2f} mph")
    print(f"Peak longitudinal acceleration: {result.peak_longitudinal_g:.2f} g")
    print(f"Grip-limited time: {result.grip_limited_s:.2f} s")
    if args.trace is not None:
        print(f"Trace: {args.trace}")
    print_risk(tune)


def format_metric(value: float | None, units: str) -> str:
    return "unreached in this run" if value is None else f"{value:.2f} {units}"


def main() -> None:
    parser = argparse.ArgumentParser(prog="simulator")
    sub = parser.add_subparsers(dest="command", required=True)

    engine_parser = sub.add_parser("engine", help="Simulate engine tuning")
    engine_parser.add_argument("--vehicle", type=Path, help="Read the engine from a vehicle YAML preset")
    engine_parser.set_defaults(func=cmd_engine)

    acceleration_parser = sub.add_parser("acceleration", help="Run a full-throttle quarter mile")
    acceleration_parser.add_argument("--vehicle", type=Path, default=EXAMPLE_VEHICLE, help="Vehicle YAML preset")
    acceleration_parser.add_argument("--grip", type=float, help="Override the preset's longitudinal grip coefficient")
    acceleration_parser.add_argument("--final-drive", type=float, help="Override the preset's final drive ratio")
    acceleration_parser.add_argument(
        "--top-speed", action="store_true",
        help=f"Continue past the quarter mile for a {TOP_SPEED_RUN_S:g}-second top-speed run",
    )
    acceleration_parser.add_argument("--trace", type=Path, help="Write per-step telemetry to this CSV path")
    acceleration_parser.set_defaults(func=cmd_acceleration)
    for command in (engine_parser, acceleration_parser):
        command.add_argument("--boost", type=float, default=0.0, help="Boost pressure in psi")
        command.add_argument("--afr", type=float, default=14.7, help="Air-fuel ratio")
        command.add_argument("--timing", type=float, default=0.0, help="Ignition timing advance (deg)")

    args = parser.parse_args()
    try:
        args.func(args)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
