import pytest

from simulator.models.engine import (
    EXAMPLE_ENGINE,
    TuningState,
    boosted_torque_at,
    detonation_risk,
)


def test_torque_at_known_point():
    # 3000 rpm is an exact reference point in EXAMPLE_ENGINE's curve
    assert EXAMPLE_ENGINE.torque_at(3000) == pytest.approx(350, rel=1e-6)


def test_torque_at_clamps_below_idle():
    # Below idle should clamp to idle RPM's interpolated torque, not
    # extrapolate off the curve
    below_idle_torque = EXAMPLE_ENGINE.torque_at(100)
    at_idle_torque = EXAMPLE_ENGINE.torque_at(EXAMPLE_ENGINE.idle_rpm)
    assert below_idle_torque == pytest.approx(at_idle_torque)


def test_torque_at_clamps_above_redline():
    above_redline_torque = EXAMPLE_ENGINE.torque_at(9000)
    at_redline_torque = EXAMPLE_ENGINE.torque_at(EXAMPLE_ENGINE.redline_rpm)
    assert above_redline_torque == pytest.approx(at_redline_torque)


def test_power_increases_then_the_curve_is_positive():
    # Sanity check: power should be positive everywhere in range
    for rpm, _ in EXAMPLE_ENGINE.torque_curve_nm:
        assert EXAMPLE_ENGINE.power_at(rpm) > 0


def test_boost_increases_torque():
    tune_stock = TuningState(boost_psi=0.0)
    tune_boosted = TuningState(boost_psi=10.0)
    stock_torque = boosted_torque_at(EXAMPLE_ENGINE, tune_stock, 4000)
    boosted_torque = boosted_torque_at(EXAMPLE_ENGINE, tune_boosted, 4000)
    assert boosted_torque > stock_torque


def test_detonation_risk_is_low_for_safe_tune():
    safe_tune = TuningState(boost_psi=0.0, afr=13.0, ignition_timing_advance_deg=0.0)
    assert detonation_risk(safe_tune) < 0.1


def test_detonation_risk_is_high_for_lean_high_boost_advanced_timing():
    risky_tune = TuningState(boost_psi=18.0, afr=15.5, ignition_timing_advance_deg=14.0)
    assert detonation_risk(risky_tune) > 0.7


def test_detonation_risk_is_bounded_zero_to_one():
    extreme_tune = TuningState(boost_psi=100.0, afr=25.0, ignition_timing_advance_deg=50.0)
    risk = detonation_risk(extreme_tune)
    assert 0.0 <= risk <= 1.0
