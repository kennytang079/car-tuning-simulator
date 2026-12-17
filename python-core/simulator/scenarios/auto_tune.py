"""Search per-circuit setups, then validate finalists in the traffic simulation."""

from dataclasses import asdict, dataclass, replace
from math import inf

from simulator.constants import MPS_PER_MPH
from simulator.models.aero import downforce_factor, drag_force_factor, effective_drag_coefficient
from simulator.models.engine import TuningState, detonation_risk
from simulator.scenarios.lap import LapResult, run_lap
from simulator.scenarios.race import ROUND_IDS, circuit_data, describe_round, run_round_race
from simulator.track import Track
from simulator.vehicle import VehicleSpec


@dataclass(frozen=True)
class TuneLimits:
    min_mass_kg: float = 1050
    max_grip: float = 1.65
    max_boost_psi: float = 14
    max_downforce: float = 3


@dataclass(frozen=True)
class Setup:
    mass_kg: float
    grip: float
    boost_psi: float
    brake_bias_pct: float
    final_drive: float
    drag_coefficient: float
    downforce_coefficient: float

    @classmethod
    def from_car(cls, vehicle: VehicleSpec, tune: TuningState):
        return cls(vehicle.mass_kg, vehicle.peak_grip_coefficient, tune.boost_psi,
                   100 * vehicle.brakes.bias_front_fraction, vehicle.drivetrain.final_drive, vehicle.drag_coefficient,
                   vehicle.downforce_coefficient)

    def apply(self, vehicle: VehicleSpec, tune: TuningState) -> tuple[VehicleSpec, TuningState]:
        return replace(
            vehicle, mass_kg=self.mass_kg, peak_grip_coefficient=self.grip, drag_coefficient=self.drag_coefficient,
            downforce_coefficient=self.downforce_coefficient,
            brakes=replace(vehicle.brakes, bias_front_fraction=self.brake_bias_pct / 100),
            drivetrain=replace(vehicle.drivetrain, final_drive=self.final_drive),
        ), replace(tune, boost_psi=self.boost_psi)


def _values(start: Setup, limits: TuneLimits) -> dict[str, tuple[float, ...]]:
    min_mass = min(start.mass_kg, limits.min_mass_kg)
    max_grip = max(start.grip, limits.max_grip)
    max_boost = max(start.boost_psi, limits.max_boost_psi)

    def sweep(a: float, b: float) -> tuple[float, ...]:
        return round((a + b) / 2, 4), b

    return {
        "mass_kg": sweep(start.mass_kg, min_mass),
        "grip": sweep(start.grip, max_grip),
        "boost_psi": sweep(start.boost_psi, max_boost),
        "brake_bias_pct": (58, 64, 70, 74, 78, 82, 86, start.brake_bias_pct),
        "final_drive": tuple(round(start.final_drive * factor, 4) or start.final_drive
                             for factor in (0.84, 0.92, 1, 1.08, 1.16)),
        "drag_coefficient": sweep(start.drag_coefficient, round(start.drag_coefficient * 0.75, 4)),
        "downforce_coefficient": tuple(round(limits.max_downforce * i / 4, 4) for i in range(5)),
    }


def _shortlist(vehicle: VehicleSpec, tune: TuningState, track: Track, start: Setup,
               limits: TuneLimits) -> tuple[list[Setup], dict[Setup, LapResult]]:
    choices = _values(start, limits)
    trials: dict[Setup, LapResult] = {}

    def evaluate(setup: Setup) -> None:
        if setup not in trials:
            car, settings = setup.apply(vehicle, tune)
            trials[setup] = run_lap(car, settings, track)

    package = {key: choices[key][-1] for key in ("mass_kg", "grip", "boost_psi", "drag_coefficient")}
    for seed in (start, replace(start, **package)):
        evaluate(seed)
    for downforce in choices["downforce_coefficient"]:
        evaluate(replace(start, **package, downforce_coefficient=downforce))

    def best() -> list[Setup]:
        return sorted(
            (setup for setup, lap in trials.items() if lap.lap_time_s is not None),
            key=lambda setup: trials[setup].lap_time_s,
        )[:3]

    # Keep multiple combinations between sweeps so gearing and bias can
    # respond to the grip/weight changes rather than to the baseline alone.
    for _ in range(2):
        for setup in best():
            for name, values in choices.items():
                for value in values:
                    evaluate(replace(setup, **{name: value}))
    for setup in best():
        for direction in (-1, 1):
            evaluate(replace(setup, brake_bias_pct=min(100, max(0, setup.brake_bias_pct + direction))))
            ratio = setup.final_drive * (1 + direction * 0.025)
            evaluate(replace(setup, final_drive=round(ratio, 4) or ratio))
            ceiling = max(start.downforce_coefficient, limits.max_downforce)
            downforce = min(ceiling, max(0, setup.downforce_coefficient + direction * limits.max_downforce / 16))
            evaluate(replace(setup, downforce_coefficient=round(downforce, 4)))
    return best(), trials


def _race_metrics(race: dict, laps: int) -> dict:
    for rank, entrant in enumerate(race["entrants"], 1):
        if entrant["code"] == "YOU":
            progress = entrant["progress_at_flag"]
            reference = entrant["progress_at_reference"]
            return {
                "position": rank if entrant["finish"] is not None else None,
                "finish_s": entrant["finish"], "laps": entrant["laps"], "stops": entrant["stops"],
                "planned_pit_lap": entrant["pit_lap"],
                "gap_laps": max(0, laps - max(0.0, progress)) if progress is not None else None,
                "reference_gap_laps": max(0, laps - max(0.0, reference)) if reference is not None else
                max(0, laps - max(0.0, progress)) if progress is not None else None,
            }
    return {"position": None, "finish_s": None, "laps": 0, "stops": 0, "planned_pit_lap": None,
            "gap_laps": None, "reference_gap_laps": None}


def _score(metrics: dict, lap_time: float | None) -> tuple:
    return (
        metrics["reference_gap_laps"] if metrics["reference_gap_laps"] is not None else inf,
        metrics["position"] if metrics["position"] is not None else inf,
        metrics["finish_s"] if metrics["finish_s"] is not None else inf,
        lap_time if lap_time is not None else inf,
    )


def _modifications(original: Setup, chosen: Setup, vehicle: VehicleSpec, tune: TuningState,
                   track: Track, optimized_time: float) -> list[dict]:
    changes = []
    for field, before in asdict(original).items():
        after = getattr(chosen, field)
        if abs(before - after) < 1e-8:
            continue
        reverted, settings = replace(chosen, **{field: before}).apply(vehicle, tune)
        reverted_time = run_lap(reverted, settings, track).lap_time_s
        changes.append({
            "field": field, "before": before, "after": after,
            "gain_s": reverted_time - optimized_time if reverted_time is not None else None,
        })
    return changes


def tune_all_rounds(vehicle: VehicleSpec, tune: TuningState, laps: int, stop_once: bool,
                    pit_lap: int | None, limits: TuneLimits = TuneLimits()) -> dict:
    starting = Setup.from_car(vehicle, tune)
    starting_rounds, tuned_rounds, summary = [], [], []
    strategies = [(False, None), *((True, lap) for lap in range(1, laps))]
    for slug in ROUND_IDS:
        track, rivals, _ = circuit_data(slug)
        candidates, tested = _shortlist(vehicle, tune, track, starting, limits)
        baseline_lap = tested[starting]
        baseline_entries, baseline_race = run_round_race(
            vehicle, tune, track, baseline_lap, rivals, laps, stop_once, pit_lap=pit_lap,
        )
        baseline = _race_metrics(baseline_race, laps)
        run_count = 1
        best_score = _score(baseline, baseline_lap.lap_time_s)
        winner, winner_strategy = starting, (stop_once, pit_lap)
        for setup in dict.fromkeys([*candidates, starting]):
            lap = tested[setup]
            if lap.lap_time_s is None:
                continue
            car, settings = setup.apply(vehicle, tune)
            for do_stop, window in strategies:
                if setup == starting and (do_stop, window) == (stop_once, pit_lap):
                    continue
                _, race = run_round_race(
                    car, settings, track, lap, rivals, laps, do_stop, pit_lap=window, replay=False,
                    reference_time_s=baseline_race["flag_s"],
                )
                run_count += 1
                score = _score(_race_metrics(race, laps), lap.lap_time_s)
                if score < best_score:
                    best_score, winner, winner_strategy = score, setup, (do_stop, window)

        tuned_car, tuned_settings = winner.apply(vehicle, tune)
        tuned_lap = tested[winner]
        tuned_entries, tuned_race = run_round_race(
            tuned_car, tuned_settings, track, tuned_lap, rivals, laps,
            winner_strategy[0], pit_lap=winner_strategy[1],
            reference_time_s=baseline_race["flag_s"],
        )
        tuned = _race_metrics(tuned_race, laps)
        benchmark = min(rivals, key=lambda driver: driver["lap_time_s"])
        reference_speed_sq = (120 * MPS_PER_MPH)**2
        drag_gain = drag_force_factor(winner.drag_coefficient, vehicle.frontal_area_m2, winner.downforce_coefficient)
        base_drag = drag_force_factor(winner.drag_coefficient, vehicle.frontal_area_m2)
        starting_rounds.append(describe_round(slug, vehicle, tune, baseline_lap, baseline_entries, baseline_race))
        tuned_rounds.append(describe_round(slug, tuned_car, tuned_settings, tuned_lap, tuned_entries, tuned_race))
        summary.append({
            "id": slug, "name": track.name, "setup": asdict(winner),
            "baseline_lap_s": baseline_lap.lap_time_s, "tuned_lap_s": tuned_lap.lap_time_s,
            "benchmark_lap_s": benchmark["lap_time_s"], "benchmark_driver": benchmark["name"],
            "benchmark_estimated": slug == "switchback",
            "reference_clock_s": baseline_race["flag_s"],
            "baseline": baseline, "tuned": tuned,
            "baseline_knock": detonation_risk(tune), "tuned_knock": detonation_risk(tuned_settings),
            "strategy": {"stop": winner_strategy[0] and tuned["planned_pit_lap"] is not None,
                         "pit_lap": tuned["planned_pit_lap"]},
            "aero": {
                "downforce_coefficient": winner.downforce_coefficient,
                "effective_cd": effective_drag_coefficient(winner.drag_coefficient, winner.downforce_coefficient),
                "downforce_at_120_mph_n": downforce_factor(
                    winner.downforce_coefficient, vehicle.frontal_area_m2
                ) * reference_speed_sq,
                "drag_penalty_at_120_mph_n": (drag_gain - base_drag) * reference_speed_sq,
            },
            "lap_trials": len(tested), "race_trials": run_count,
            "changes": _modifications(starting, winner, vehicle, tune, track, tuned_lap.lap_time_s)
            if tuned_lap.lap_time_s is not None else [],
        })
    closest = min(
        (round_ for round_ in summary if not round_["benchmark_estimated"] and round_["tuned"]["position"] is not None),
        key=lambda round_: (round_["tuned"]["reference_gap_laps"], round_["tuned"]["position"],
                            round_["tuned_lap_s"] - round_["benchmark_lap_s"]),
        default=None,
    )
    return {"laps": laps, "summary": summary, "starting_rounds": starting_rounds, "rounds": tuned_rounds,
            "apply_round_id": closest["id"] if closest else None}
