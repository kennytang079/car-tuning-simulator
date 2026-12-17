import pytest

from simulator.models.engine import TuningState
from simulator.scenarios.lap import run_lap
from simulator.scenarios.race import REAL_TRACKS, circuit_data, race_rounds, recorded_round, run_round_race
from simulator.vehicle import EXAMPLE_VEHICLE, load_vehicle


@pytest.mark.parametrize("slug,length,best_time", [
    ("silverstone", 5891, 84.892),
    ("monza", 5793, 78.792),
    ("suzuka", 5807, 86.983),
])
def test_benchmark_is_closed_and_drivers_have_complete_timed_traces(slug, length, best_time):
    track, data = recorded_round(slug)
    assert track.length_m == length
    first, last = track.points[0], track.points[-1]
    assert (first.x_m, first.y_m) == (last.x_m, last.y_m)
    assert {driver["code"] for driver in data["rivals"]} == {"ANT", "VER", "HAM"}
    assert min(driver["lap_time_s"] for driver in data["rivals"]) == pytest.approx(best_time)
    for driver in data["rivals"]:
        trace = driver["profile"]
        assert trace[0][:2] == [0, 0]
        assert trace[-1][:2] == [driver["lap_time_s"], 1]
        assert all(a[0] < b[0] and a[1] < b[1] for a, b in zip(trace, trace[1:]))


@pytest.fixture(scope="module")
def rounds():
    return race_rounds(load_vehicle(EXAMPLE_VEHICLE), TuningState(4, 12.5))


def test_all_rounds_include_our_car_and_identify_estimated_laps(rounds):
    assert [round_["id"] for round_ in rounds] == [*REAL_TRACKS, "switchback"]
    for round_ in rounds:
        assert len(round_["entries"]) == 4
        own = round_["entries"][0]
        assert own["code"] == "YOU"
        assert own["lap_time_s"] > 0
        assert own["profile"][-1][1] == 1
        assert len(round_["map"]) == len(round_["phases"])
        kind = "Pace estimate" if round_["id"] == "switchback" else "2025 Q3 telemetry"
        assert all(driver["source"] == kind for driver in round_["entries"][1:])


def test_grid_launch_passing_service_and_flag_are_simulated(rounds):
    for round_ in rounds:
        race = round_["race"]
        entrants = race["entrants"]
        assert race["flag_s"] == pytest.approx(entrants[0]["finish"])
        assert entrants[0]["laps"] == 5
        assert {entrant["grid"] for entrant in entrants} == {1, 2, 3, 4}
        assert all(entrant["replay"][0][1] < 0 and entrant["replay"][0][2] == 0 for entrant in entrants)
        assert all(entrant["stops"] == 1 for entrant in entrants)
        assert len([event for event in race["events"] if event["kind"] == "tires"]) == 4
        assert any(event["kind"] == "pass" for event in race["events"])
        for entrant in entrants:
            assert entrant["finish"] >= race["flag_s"]
            assert entrant["replay"][-1][4] == "Finished"
            soft_grip = [row[3] for row in entrant["replay"] if row[5] == "Soft"]
            medium_grip = [row[3] for row in entrant["replay"] if row[5] == "Medium"]
            assert min(soft_grip) < medium_grip[0] < soft_grip[0]


def test_losses_compare_each_driver_and_rank_measured_tweaks(rounds):
    for round_ in rounds:
        analysis = round_["analysis"]
        assert set(analysis["comparisons"]) == {"ANT", "VER", "HAM"}
        assert analysis["gap_s"] == pytest.approx(round_["entries"][0]["lap_time_s"] - analysis["reference_s"])
        assert all(0 <= zone["start_m"] < zone["end_m"] <= round_["length_m"] + 1e-8 for zone in analysis["zones"])
        assert analysis["zones"][0]["loss_s"] >= analysis["zones"][-1]["loss_s"] > 0
        assert analysis["tweaks"][0]["field"] == "grip"
        assert all(tweak["gain_s"] > 0 for tweak in analysis["tweaks"])


def test_explicit_pit_window_replays_same_result_as_scoring():
    vehicle = load_vehicle(EXAMPLE_VEHICLE)
    tune = TuningState(4, 12.5)
    track, rivals, _ = circuit_data("monza")
    lap = run_lap(vehicle, tune, track)
    _, replay = run_round_race(vehicle, tune, track, lap, rivals, 5, True, pit_lap=1, reference_time_s=200)
    _, score = run_round_race(
        vehicle, tune, track, lap, rivals, 5, True, pit_lap=1, replay=False, reference_time_s=200,
    )

    own = next(row for row in replay["entrants"] if row["code"] == "YOU")
    scored = next(row for row in score["entrants"] if row["code"] == "YOU")
    assert own["pit_lap"] == 1 and own["stops"] == 1
    assert own["finish"] == scored["finish"]
    assert own["progress_at_flag"] == scored["progress_at_flag"]
    assert 0 < own["progress_at_reference"] < own["progress_at_flag"]
    assert own["progress_at_reference"] == scored["progress_at_reference"]
    assert scored["replay"] == []
