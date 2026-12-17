from dataclasses import replace

import pytest

from simulator.models.engine import TuningState
from simulator.scenarios.lap import run_lap
from simulator.track import EXAMPLE_TRACK, load_track
from simulator.vehicle import EXAMPLE_VEHICLE, load_vehicle


@pytest.fixture
def lap_inputs():
    return load_vehicle(EXAMPLE_VEHICLE), TuningState(4, 12.5), load_track(EXAMPLE_TRACK)


def test_track_and_lap_close_with_continuous_speed(lap_inputs):
    vehicle, tune, track = lap_inputs
    first, last = track.points[0], track.points[-1]
    assert (first.x_m, first.y_m) == (last.x_m, last.y_m)
    assert 3000 < track.length_m < 4000
    assert all(0 < b.distance_m - a.distance_m <= 5.000001 for a, b in zip(track.points, track.points[1:]))

    lap = run_lap(vehicle, tune, track)
    assert lap.lap_time_s == lap.samples[-1].time_s
    assert sum(lap.sector_times_s) == pytest.approx(lap.lap_time_s)
    assert len(lap.sector_times_s) == 3
    assert lap.samples[0].speed_mps == lap.samples[-1].speed_mps > 0
    assert all(a.time_s < b.time_s for a, b in zip(lap.samples, lap.samples[1:]))
    assert {"braking", "cornering", "accelerating"} <= {row.phase for row in lap.samples}


def test_lap_responds_to_setup_changes(lap_inputs):
    vehicle, tune, track = lap_inputs
    baseline = run_lap(vehicle, tune, track)
    heavier = run_lap(replace(vehicle, mass_kg=1600), tune, track)
    grippier = run_lap(replace(vehicle, peak_grip_coefficient=1.25), tune, track)
    front_bias = replace(vehicle.brakes, bias_front_fraction=0.74)
    changed_bias = run_lap(replace(vehicle, brakes=front_bias), tune, track)
    assert grippier.lap_time_s < changed_bias.lap_time_s < baseline.lap_time_s < heavier.lap_time_s
    assert [row.phase for row in changed_bias.samples] != [row.phase for row in baseline.samples]


def test_finer_mesh_gives_consistent_lap_time(lap_inputs):
    vehicle, tune, track = lap_inputs
    fine = load_track(EXAMPLE_TRACK, step_m=2.5)
    assert run_lap(vehicle, tune, fine).lap_time_s == pytest.approx(run_lap(vehicle, tune, track).lap_time_s, abs=0.6)


def test_zero_torque_has_no_timed_lap(lap_inputs):
    vehicle, tune, track = lap_inputs
    vehicle = replace(vehicle, engine=replace(vehicle.engine, torque_curve_nm=[(1000, 0), (6000, 0)]))
    result = run_lap(vehicle, tune, track)
    assert result.lap_time_s is None
    assert len(result.samples) == len(track.points)
    assert all(row.time_s is None and row.speed_mps == 0 for row in result.samples)
