from dataclasses import replace
from math import sqrt

import pytest

from simulator.models.drivetrain import Drivetrain
from simulator.models.engine import EngineSpec, TuningState
from simulator.scenarios.acceleration import (
    GRAVITY_MPS2,
    MPS_PER_MPH,
    QUARTER_MILE_M,
    TOP_SPEED_RUN_S,
    run_acceleration,
)
from simulator.vehicle import EXAMPLE_VEHICLE, load_vehicle


@pytest.fixture
def vehicle():
    return load_vehicle(EXAMPLE_VEHICLE)


def test_drivetrain_converts_torque_and_speed():
    drivetrain = Drivetrain((3.0, 1.5), 4.0, 0.9, 0.3)
    assert drivetrain.wheel_force(300, 0) == pytest.approx(10_800)
    assert drivetrain.rpm_at_speed(drivetrain.speed_at_rpm(2500, 1), 1) == pytest.approx(2500)


def test_grip_limited_run_matches_constant_acceleration(vehicle):
    vehicle = replace(
        vehicle,
        drivetrain=Drivetrain((1.0,), 1.0, 1.0, 0.33),
        engine=EngineSpec("Constant torque", [(1000, 10_000), (6000, 10_000)], 6800, 850),
        drag_coefficient=0,
    )
    result = run_acceleration(vehicle, TuningState())
    acceleration = vehicle.peak_grip_coefficient * vehicle.driven_weight_fraction * GRAVITY_MPS2
    expected_time = sqrt(2 * QUARTER_MILE_M / acceleration)
    assert result.zero_to_sixty_s == pytest.approx(60 * MPS_PER_MPH / acceleration)
    assert result.quarter_mile_s == pytest.approx(expected_time, abs=0.001)
    assert result.quarter_mile_trap_speed_mph == pytest.approx(
        acceleration * expected_time / MPS_PER_MPH, abs=0.01
    )
    assert result.grip_limited_s == pytest.approx(result.quarter_mile_s)
    assert result.samples[-1].distance_m == QUARTER_MILE_M


def test_boost_improves_finish_speed_and_grip_improves_launch(vehicle):
    stock = run_acceleration(vehicle, TuningState())
    boosted = run_acceleration(vehicle, TuningState(boost_psi=8))
    grippier = run_acceleration(replace(vehicle, peak_grip_coefficient=1.25), TuningState(boost_psi=8))
    assert boosted.quarter_mile_trap_speed_mph > stock.quarter_mile_trap_speed_mph
    assert boosted.peak_longitudinal_g == stock.peak_longitudinal_g
    assert grippier.zero_to_sixty_s < boosted.zero_to_sixty_s
    assert [s.gear for s in boosted.samples] == sorted(s.gear for s in boosted.samples)
    assert boosted.samples[-1].gear > 1
    assert all(s.rpm <= vehicle.engine.redline_rpm for s in boosted.samples)


def test_afr_and_timing_leave_acceleration_unchanged(vehicle):
    first = run_acceleration(vehicle, TuningState(8, 12.5, 0))
    second = run_acceleration(vehicle, TuningState(8, 14.7, 5))
    assert first == second


def test_unreached_targets_and_terminal_speed(vehicle):
    drive = replace(vehicle.drivetrain, gear_ratios=(3.5,), final_drive=20)
    result = run_acceleration(replace(vehicle, drivetrain=drive), TuningState(), max_time_s=2)
    assert result.zero_to_sixty_s is None
    assert result.quarter_mile_s is None
    assert result.quarter_mile_trap_speed_mph is None
    assert result.samples[-1].time_s == 2
    assert result.samples[-1].speed_mps == pytest.approx(
        drive.speed_at_rpm(vehicle.engine.redline_rpm, 0)
    )


def test_top_speed_run_reaches_target_with_taller_fifth_gear(vehicle):
    tune = TuningState(boost_psi=4)
    quarter = run_acceleration(vehicle, tune)
    extended = run_acceleration(vehicle, tune, max_time_s=TOP_SPEED_RUN_S, stop_at_quarter=False)
    old_drive = replace(vehicle.drivetrain, gear_ratios=(*vehicle.drivetrain.gear_ratios[:-1], 0.8))
    old_result = run_acceleration(
        replace(vehicle, drivetrain=old_drive), tune, max_time_s=TOP_SPEED_RUN_S, stop_at_quarter=False
    )

    assert extended.samples[-1].time_s == TOP_SPEED_RUN_S
    assert extended.quarter_mile_s == quarter.quarter_mile_s
    assert extended.quarter_mile_trap_speed_mph == quarter.quarter_mile_trap_speed_mph
    assert extended.samples[-1].gear == 5
    assert old_result.peak_speed_mph < 180
    assert 180 <= extended.peak_speed_mph <= 200
