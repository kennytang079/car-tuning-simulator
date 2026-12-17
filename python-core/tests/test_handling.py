from dataclasses import replace
from math import sqrt

import pytest

from simulator.constants import GRAVITY_MPS2, MPS_PER_MPH
from simulator.models.aero import downforce_factor, drag_force_factor
from simulator.models.engine import TuningState
from simulator.scenarios.acceleration import run_acceleration
from simulator.scenarios.braking import run_braking
from simulator.scenarios.cornering import run_cornering
from simulator.vehicle import EXAMPLE_VEHICLE, load_vehicle


@pytest.fixture
def vehicle():
    return load_vehicle(EXAMPLE_VEHICLE)


def test_no_drag_stop_matches_constant_deceleration(vehicle):
    result = run_braking(replace(vehicle, drag_coefficient=0), 60)
    speed = 60 * MPS_PER_MPH
    deceleration = result.peak_deceleration_g * GRAVITY_MPS2
    assert result.stopping_time_s == pytest.approx(speed / deceleration)
    assert result.stopping_distance_m == pytest.approx(speed**2 / (2 * deceleration))
    assert result.samples[0].distance_m == result.samples[-1].speed_mps == 0
    assert result.samples[-1].distance_m == result.stopping_distance_m


def test_brake_bias_changes_which_axle_limits_the_stop(vehicle):
    rear_limited = run_braking(vehicle)
    closer_to_balanced = run_braking(replace(vehicle, brakes=replace(vehicle.brakes, bias_front_fraction=0.74)))
    front_heavy = run_braking(replace(vehicle, brakes=replace(vehicle.brakes, bias_front_fraction=0.95)))
    assert closer_to_balanced.stopping_distance_m < rear_limited.stopping_distance_m
    assert front_heavy.stopping_distance_m > closer_to_balanced.stopping_distance_m
    assert rear_limited.limit == "Rear tire grip"
    assert front_heavy.limit == "Front tire grip"


def test_weight_and_grip_change_both_scenarios(vehicle):
    heavy = replace(vehicle, mass_kg=1600)
    sticky = replace(vehicle, peak_grip_coefficient=1.25)
    assert run_braking(sticky).stopping_distance_m < run_braking(vehicle).stopping_distance_m
    assert run_braking(heavy).stopping_distance_m > run_braking(vehicle).stopping_distance_m
    assert run_cornering(sticky).max_speed_mps > run_cornering(vehicle).max_speed_mps
    assert run_cornering(heavy).max_speed_mps < run_cornering(vehicle).max_speed_mps


def test_corner_radius_scales_speed_but_leaves_lateral_limit_unchanged(vehicle):
    tight = run_cornering(vehicle, 25)
    wide = run_cornering(vehicle, 100)
    assert wide.lateral_g == pytest.approx(tight.lateral_g)
    assert wide.max_speed_mps == pytest.approx(2 * tight.max_speed_mps)
    assert wide.max_speed_mps == pytest.approx(sqrt(100 * wide.lateral_g * GRAVITY_MPS2))
    point = next(sample for sample in wide.samples if sample.radius_m == 100)
    assert point.speed_mps == pytest.approx(wide.max_speed_mps)


def test_downforce_trades_terminal_speed_for_cornering_and_braking(vehicle):
    wing = replace(vehicle, downforce_coefficient=1.5)
    area = vehicle.frontal_area_m2
    assert downforce_factor(wing.downforce_coefficient, area) > 0
    assert drag_force_factor(vehicle.drag_coefficient, area, wing.downforce_coefficient) == pytest.approx(
        drag_force_factor(vehicle.drag_coefficient + 0.12 * 1.5**2, area)
    )
    settings = TuningState(4, 12.5)
    baseline = run_acceleration(vehicle, settings, dt=0.1, stop_at_quarter=False)
    with_wing = run_acceleration(wing, settings, dt=0.1, stop_at_quarter=False)
    assert with_wing.peak_speed_mph < baseline.peak_speed_mph
    assert run_braking(wing, 120).stopping_distance_m < run_braking(vehicle, 120).stopping_distance_m
    assert run_cornering(wing, 65).max_speed_mps > run_cornering(vehicle, 65).max_speed_mps
