"""
Engine model: torque-vs-RPM curve, forced induction, and a basic
detonation-risk heuristic.

Simplification note: real engines have torque curves shaped by valve
timing, intake/exhaust tuning, and volumetric efficiency. Here we start
from a small set of (rpm, torque_nm) reference points and interpolate.
Good enough to be directionally correct; swap in a more detailed VE-based
model later without changing the public interface.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np


@dataclass
class EngineSpec:
    """Baseline (naturally aspirated, stock tune) engine definition."""

    name: str
    # Reference torque curve as (rpm, torque_nm) pairs, low to high RPM.
    torque_curve_nm: list[tuple[float, float]]
    redline_rpm: float
    idle_rpm: float = 900.0

    def torque_at(self, rpm: float) -> float:
        """Interpolated naturally-aspirated torque (Nm) at a given RPM."""
        rpm = float(np.clip(rpm, self.idle_rpm, self.redline_rpm))
        rpms, torques = zip(*self.torque_curve_nm)
        return float(np.interp(rpm, rpms, torques))

    def power_at(self, rpm: float) -> float:
        """Power in kW at a given RPM. P = T * omega."""
        torque_nm = self.torque_at(rpm)
        omega = rpm * 2 * np.pi / 60.0
        return torque_nm * omega / 1000.0


@dataclass
class TuningState:
    """User-adjustable tuning parameters for the engine."""

    boost_psi: float = 0.0          # 0 for naturally aspirated
    afr: float = 14.7               # stoichiometric for gasoline
    ignition_timing_advance_deg: float = 0.0  # relative to stock baseline


def boosted_torque_at(engine: EngineSpec, tune: TuningState, rpm: float) -> float:
    """
    Torque at a given RPM after applying forced induction.

    Simplification: boost increases air mass into the cylinder roughly
    linearly with absolute boost pressure. This ignores turbo lag,
    spool characteristics, and intercooler efficiency -- all good
    candidates for a later, higher-fidelity version.
    """
    base_torque = engine.torque_at(rpm)
    # ~7% more torque per psi of boost is a common rough rule of thumb
    # for a healthy, well-supported forced-induction setup.
    boost_multiplier = 1.0 + (tune.boost_psi * 0.07)
    return base_torque * boost_multiplier


def detonation_risk(tune: TuningState) -> float:
    """
    Returns a risk score in [0, 1] for engine knock/detonation given the
    current tune. This is a heuristic, not a combustion simulation --
    documented here so it's easy to replace later.

    Rough logic:
      - Leaner AFR (higher number) than stoichiometric raises combustion
        temperature -> higher knock risk.
      - Higher boost raises cylinder pressure -> higher knock risk.
      - Advanced ignition timing raises peak pressure earlier -> higher
        knock risk.
    These three combine multiplicatively, then are squashed to [0, 1].
    """
    afr_factor = max(0.0, (tune.afr - 12.5) / 5.0)       # 12.5 = safe-rich ref
    boost_factor = max(0.0, tune.boost_psi / 20.0)        # 20 psi ~ high end
    timing_factor = max(0.0, tune.ignition_timing_advance_deg / 15.0)

    raw = afr_factor + boost_factor + timing_factor
    # squash with a simple saturating function
    return float(1 - np.exp(-raw))


# --- Example reference engine, used in tests/CLI until real data is added ---
EXAMPLE_ENGINE = EngineSpec(
    name="2.0L Turbo I4 (example)",
    torque_curve_nm=[
        (1000, 150),
        (2000, 280),
        (3000, 350),
        (4000, 380),
        (5000, 370),
        (6000, 330),
        (6500, 300),
    ],
    redline_rpm=6800,
    idle_rpm=850,
)
