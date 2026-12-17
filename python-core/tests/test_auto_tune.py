import pytest

from simulator.models.engine import TuningState
from simulator.scenarios.auto_tune import TuneLimits, tune_all_rounds
from simulator.scenarios.race import REAL_TRACKS, ROUND_IDS
from simulator.vehicle import EXAMPLE_VEHICLE, load_vehicle


def test_auto_tune_reruns_the_four_tracks_and_keeps_the_starting_reference():
    vehicle = load_vehicle(EXAMPLE_VEHICLE)
    result = tune_all_rounds(vehicle, TuningState(4, 12.5), laps=3, stop_once=True, pit_lap=None)
    assert [round_["id"] for round_ in result["summary"]] == list(ROUND_IDS)
    for summary, original, tuned in zip(result["summary"], result["starting_rounds"], result["rounds"]):
        assert summary["id"] == original["id"] == tuned["id"]
        assert summary["baseline_lap_s"] == original["entries"][0]["lap_time_s"]
        assert summary["tuned_lap_s"] == tuned["entries"][0]["lap_time_s"]
        assert summary["tuned_lap_s"] < summary["baseline_lap_s"]
        assert summary["tuned"]["reference_gap_laps"] < summary["baseline"]["reference_gap_laps"]
        assert summary["reference_clock_s"] == original["race"]["flag_s"]
        assert summary["race_trials"] >= 4
        assert summary["setup"]["mass_kg"] >= TuneLimits().min_mass_kg
        assert summary["setup"]["grip"] <= TuneLimits().max_grip
        assert summary["setup"]["boost_psi"] <= TuneLimits().max_boost_psi
        assert 0 <= summary["setup"]["downforce_coefficient"] <= TuneLimits().max_downforce
        assert summary["benchmark_lap_s"] == pytest.approx(min(entry["lap_time_s"] for entry in tuned["entries"][1:]))
        ours = next(entrant for entrant in tuned["race"]["entrants"] if entrant["code"] == "YOU")
        assert ours["replay"] and ours["pit_lap"] == summary["strategy"]["pit_lap"]
    recorded = [round_ for round_ in result["summary"] if round_["id"] in REAL_TRACKS]
    applied = min(recorded, key=lambda round_: round_["tuned"]["reference_gap_laps"])
    assert result["apply_round_id"] == applied["id"]
    assert applied["aero"]["downforce_at_120_mph_n"] > 0
    assert applied["aero"]["effective_cd"] > applied["setup"]["drag_coefficient"]
