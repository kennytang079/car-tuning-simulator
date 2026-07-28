"""
Risk engine: aggregates per-subsystem risk functions into a report.

Phase 1 gives us one real risk function already: engine.detonation_risk.
This file wires it into a general-purpose report structure that later
phases (tires, brakes, aero) will plug into the same way.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from simulator.models.engine import EngineSpec, TuningState, detonation_risk


@dataclass
class RiskItem:
    subsystem: str
    description: str
    severity: float  # 0..1
    suggestion: str


@dataclass
class RiskReport:
    items: list[RiskItem] = field(default_factory=list)

    @property
    def overall_severity(self) -> float:
        """Simple aggregate: worst single risk dominates, others add a bit.
        Revisit this weighting once more subsystems are wired in --
        documented here explicitly since it's a modeling choice, not a
        physical fact."""
        if not self.items:
            return 0.0
        worst = max(item.severity for item in self.items)
        others = sum(item.severity for item in self.items) - worst
        return min(1.0, worst + 0.15 * others)


def assess_engine_risk(tune: TuningState) -> list[RiskItem]:
    score = detonation_risk(tune)
    items = []
    if score > 0.05:
        items.append(
            RiskItem(
                subsystem="engine",
                description=(
                    f"Detonation/knock risk estimated at {score:.0%} given "
                    f"{tune.boost_psi:.1f} psi boost, AFR {tune.afr:.1f}, "
                    f"{tune.ignition_timing_advance_deg:.1f} deg timing advance."
                ),
                severity=score,
                suggestion=(
                    "Consider richening AFR, reducing boost, or pulling "
                    "ignition timing to lower detonation risk."
                ),
            )
        )
    return items


def build_risk_report(tune: TuningState) -> RiskReport:
    """
    Entry point for Phase 1. As tires/suspension/brakes/aero models land
    in later phases, add assess_<subsystem>_risk() functions here and
    extend this function to call them -- keep each assessor independently
    testable (see docs/ARCHITECTURE.md).
    """
    items: list[RiskItem] = []
    items.extend(assess_engine_risk(tune))
    return RiskReport(items=items)
