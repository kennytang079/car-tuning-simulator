"""
CLI entry point.

Usage:
    python -m simulator engine --boost 8 --afr 12.5 --timing 5

Prints the tuned torque/power curve and any engine risk flags for the
example reference engine. This is deliberately minimal in Phase 1 --
it will grow a subcommand per scenario as those phases are implemented.
"""

from __future__ import annotations

import argparse

from simulator.models.engine import EXAMPLE_ENGINE, TuningState, boosted_torque_at
from simulator.risk.scoring import build_risk_report


def cmd_engine(args: argparse.Namespace) -> None:
    tune = TuningState(
        boost_psi=args.boost,
        afr=args.afr,
        ignition_timing_advance_deg=args.timing,
    )

    print(f"Engine: {EXAMPLE_ENGINE.name}")
    print(f"Tune: boost={tune.boost_psi} psi, AFR={tune.afr}, "
          f"timing={tune.ignition_timing_advance_deg} deg\n")

    print(f"{'RPM':>6} {'Torque (Nm)':>14} {'Power (kW)':>12}")
    for rpm, _ in EXAMPLE_ENGINE.torque_curve_nm:
        torque = boosted_torque_at(EXAMPLE_ENGINE, tune, rpm)
        omega = rpm * 2 * 3.14159265 / 60.0
        power_kw = torque * omega / 1000.0
        print(f"{rpm:>6.0f} {torque:>14.1f} {power_kw:>12.1f}")

    report = build_risk_report(tune)
    print("\nRisk report:")
    if not report.items:
        print("  No significant risks flagged.")
    for item in report.items:
        print(f"  [{item.subsystem}] severity={item.severity:.0%}")
        print(f"    {item.description}")
        print(f"    Suggestion: {item.suggestion}")
    print(f"\nOverall severity: {report.overall_severity:.0%}")


def main() -> None:
    parser = argparse.ArgumentParser(prog="simulator")
    sub = parser.add_subparsers(dest="command", required=True)

    engine_parser = sub.add_parser("engine", help="Simulate engine tuning")
    engine_parser.add_argument("--boost", type=float, default=0.0, help="Boost pressure in psi")
    engine_parser.add_argument("--afr", type=float, default=14.7, help="Air-fuel ratio")
    engine_parser.add_argument("--timing", type=float, default=0.0, help="Ignition timing advance (deg)")
    engine_parser.set_defaults(func=cmd_engine)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
