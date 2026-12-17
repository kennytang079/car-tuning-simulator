"""Deterministic four-car race with distance-based traffic, wear, and service."""

from bisect import bisect_right
from collections.abc import Callable
from dataclasses import dataclass, field
from math import floor, sqrt

from simulator.constants import MPS_PER_MPH
from simulator.track import Track

STEP_S = 0.25
PIT_SPEED_MPS = 80 / 3.6


@dataclass
class Runner:
    code: str
    lap_time_s: float
    trace: list[list[float]]
    position: float
    reaction_s: float
    launch_accel: float
    brake_decel: float
    wear_rate: float
    pit_lap: int | None
    box_s: float
    service_time_s: float
    brake_at_speed_sq: Callable[[float], float] | None = None
    speed: float = 0.0
    age_laps: float = 0.0
    tire: str = "Soft"
    served: bool = False
    service_until: float | None = None
    passing: str | None = None
    laps: int = 0
    finish: float | None = None
    stops: int = 0
    replay: list[list] = field(default_factory=list)
    progress: list[float] = field(init=False)
    speed_scale: float = field(init=False)

    def __post_init__(self):
        self.progress = [row[1] for row in self.trace]
        distance_km = sum((b[0] - a[0]) * (a[2] + b[2]) / 7200 for a, b in zip(self.trace, self.trace[1:]))
        self.speed_scale = 1 / (3600 * distance_km)

    @property
    def grip(self) -> float:
        initial = 1.0 if self.tire == "Soft" else 0.985
        rate = self.wear_rate if self.tire == "Soft" else 0.55 * self.wear_rate
        return initial * (1 - min(0.26, rate * self.age_laps + 0.0008 * self.age_laps**2))

    def target_speed(self, position: float, length: float) -> float:
        fraction = (max(0.0, position) % length) / length
        index = min(len(self.trace) - 2, bisect_right(self.progress, fraction) - 1)
        before, after = self.trace[index:index + 2]
        blend = (fraction - before[1]) / (after[1] - before[1])
        return (before[2] + blend * (after[2] - before[2])) * self.speed_scale * length

    def in_pit(self, length: float) -> bool:
        return self.pit_lap is not None and self.pit_lap * length - 180 <= self.position < self.pit_lap * length + 100


def _next_ahead(car: Runner, cars: list[Runner], length: float) -> tuple[Runner | None, float]:
    rivals = [((other.position - car.position) % length, other)
              for other in cars
              if other is not car and other.finish is None and not other.in_pit(length)]
    if not rivals:
        return None, length
    gap, rival = min(rivals, key=lambda pair: pair[0])
    return rival, gap


def _record(car: Runner, time: float, length: float) -> None:
    state = (
        "Finished" if car.finish is not None else "Service" if car.service_until is not None
        else "Pit lane" if car.in_pit(length) else "Passing" if car.passing else "On track"
    )
    car.replay.append([round(time, 4), round(car.position / length, 7), round(car.speed / MPS_PER_MPH, 1),
                       round(100 * car.grip, 1), state, car.tire])


def simulate_grid_race(track: Track, entries: list[dict], laps: int, stop_once: bool,
                       launch_accel: float, own_brake_decel: float, *,
                       own_pit_lap: int | None = None, record_replay: bool = True,
                       own_brake_at_speed_sq: Callable[[float], float] | None = None,
                       reference_time_s: float | None = None) -> dict:
    length = track.length_m
    distances = [point.distance_m for point in track.points]
    ranked = sorted((entry for entry in entries if entry["profile"]), key=lambda entry: entry["lap_time_s"])
    grid = {entry["code"]: index for index, entry in enumerate(ranked, 1)}
    cars = []
    for i, entry in enumerate(ranked):
        own = entry["code"] == "YOU"
        pit_lap = min(laps - 1, max(1, (laps + (i % 2)) // 2)) if laps >= 3 and (stop_once or not own) else None
        if own and stop_once and own_pit_lap is not None:
            pit_lap = own_pit_lap
        cars.append(Runner(
            entry["code"], entry["lap_time_s"], entry["profile"], -5 - i * 8, 0.22 + i * 0.035,
            max(0.01, launch_accel) if own else 9.2, own_brake_decel if own else 28.0, 0.012 if own else 0.017,
            pit_lap, (pit_lap or 0) * length - 70, 3.2 if own else 2.4 + 0.15 * i,
            own_brake_at_speed_sq if own else None,
        ))
    by_code = {car.code: car for car in cars}
    events = []
    flag = None
    at_flag = {}
    at_reference = {}
    clock = 0.0
    end = min(laps * max(car.lap_time_s for car in cars) * 2 + 90,
              laps * cars[0].lap_time_s * 3 + 120, 7200)
    if record_replay:
        for car in cars:
            _record(car, 0.0, length)

    def event(time: float, car: Runner, kind: str, text: str) -> None:
        if record_replay:
            events.append({
                "time": round(time, 3), "code": car.code, "kind": kind, "text": text,
                "progress": round(car.position % length / length, 6),
            })

    for tick in range(1, int(end / STEP_S) + 1):
        time = (tick - 1) * STEP_S
        moving = [car for car in cars if car.finish is None]
        if not moving:
            break
        clock = time + STEP_S
        reference_due = reference_time_s is not None and time < reference_time_s <= clock
        previous_positions = {car.code: car.position for car in moving} if flag is None or reference_due else {}
        commands = []
        for car in moving:
            if time < car.reaction_s or car.service_until is not None and time < car.service_until:
                commands.append((car, 0, car.position))
                continue
            if car.service_until is not None:
                car.service_until = None
                car.tire = "Medium"
                car.age_laps = 0.0
                event(time, car, "tires", "fitted fresh mediums")

            distance = car.position % length
            index = bisect_right(distances, distance) - 1
            ahead_index = bisect_right(distances, (distance + 60) % length) - 1
            curved = abs(track.points[index].curvature_per_m) > 0.003
            straight = not curved and abs(track.points[ahead_index].curvature_per_m) < 0.0025
            probe = car.position + car.speed * STEP_S
            target = car.target_speed(probe, length) * (sqrt(car.grip) if curved else car.grip**0.13)
            in_pit = car.in_pit(length)
            leader, gap = _next_ahead(car, cars, length) if not in_pit else (None, length)
            if car.passing:
                rival = by_code[car.passing]
                clearance = (car.position - rival.position) % length
                if 4 < clearance < 60:
                    kind = "lapped" if car.position - rival.position > length / 2 else "passed"
                    event(time, car, "pass", f"{kind} {rival.code} on track")
                    car.passing = None
                elif rival.in_pit(length) or rival.finish is not None or gap > 80:
                    car.passing = None
            if leader and gap < 58:
                being_lapped = car.position - leader.position > length / 2
                passing_zone = straight or being_lapped and abs(track.points[index].curvature_per_m) < 0.012
                if (not car.passing and passing_zone and target > leader.speed + 1.8 and gap < 32
                    and not any(other.passing == leader.code for other in cars)):
                    car.passing = leader.code
                if car.passing == leader.code and straight:
                    target *= 1.018
                elif not car.passing or car.passing != leader.code:
                    if curved:
                        target *= 0.966
                    headway = 4 + car.speed * 0.18
                    target = min(target, max(0, leader.speed + (gap - headway) / 0.85))

            brake_decel = car.brake_at_speed_sq(car.speed**2) if car.brake_at_speed_sq else car.brake_decel
            if car.pit_lap is not None:
                entry = car.pit_lap * length - 180
                if car.position < entry:
                    target = min(target, sqrt(PIT_SPEED_MPS**2 + 2 * brake_decel * (entry - car.position)))
                if in_pit:
                    car.passing = None
                    target = min(target, PIT_SPEED_MPS)
                    if not car.served:
                        target = min(target, sqrt(max(0, 2 * brake_decel * (car.box_s - car.position))))

            # The fresh trace supplies the speed envelope. Physical rates bound
            # transitions away from it for grid launches, following and pit service.
            acceleration = car.launch_accel * car.grip / (1 + max(0, car.speed - 28) / 65)
            speed = max(0, min(car.speed + acceleration * STEP_S, max(target, car.speed - brake_decel * STEP_S)))
            position = car.position + (car.speed + speed) * STEP_S / 2
            if leader and gap < 58 and car.passing != leader.code:
                clearance = max(0, gap - 3.0 + leader.speed * STEP_S)
                position = min(position, car.position + clearance)
                speed = min(speed, clearance / STEP_S)
            if in_pit and not car.served and car.box_s - position < 0.12:
                position, speed = car.box_s, 0.0
                car.service_until = time + STEP_S + car.service_time_s
                car.served = True
                car.stops += 1
                event(time + STEP_S, car, "pit", "stopped in the pit box")
            commands.append((car, speed, position))

        crossings = []
        for car, speed, position in commands:
            old = car.position
            entered = not car.in_pit(length)
            car.age_laps += max(0, position - old) / length
            car.speed, car.position = speed, position
            if entered and car.in_pit(length):
                event(time + STEP_S, car, "pit", "entered pit lane")
            elif not entered and not car.in_pit(length):
                event(time + STEP_S, car, "pit", "rejoined the track")
            boundary = (floor(old / length) + 1) * length
            if boundary > 0 and position >= boundary:
                crossing = time + STEP_S * (boundary - old) / (position - old)
                crossings.append((crossing, car, boundary))

        for crossing, car, boundary in sorted(crossings, key=lambda item: item[0]):
            car.laps = round(boundary / length)
            if car.laps >= laps and flag is None:
                flag = crossing
                fraction = (crossing - time) / STEP_S
                at_flag = {
                    runner.code: (previous_positions[runner.code] +
                                  fraction * (runner.position - previous_positions[runner.code])) / length
                    for runner in moving
                }
                event(crossing, car, "flag", "took the checkered flag")
            if flag is not None:
                car.finish = crossing
                car.position = boundary
                car.speed = 0
                if record_replay:
                    _record(car, crossing, length)
        if reference_due:
            for car in cars:
                if car.finish is not None and car.finish <= reference_time_s:
                    position = car.position
                else:
                    last_time = car.finish if car.finish is not None else clock
                    last_position = car.position
                    previous = previous_positions[car.code]
                    portion = (reference_time_s - time) / (last_time - time)
                    position = previous + portion * (last_position - previous)
                at_reference[car.code] = position / length
        if record_replay and tick % 3 == 0:
            for car in moving:
                if car.finish is None:
                    _record(car, time + STEP_S, length)

    order = sorted(cars, key=lambda car: (-car.laps, car.finish if car.finish is not None else float("inf"), -car.position))
    return {
        "flag_s": flag,
        "end_s": max(car.replay[-1][0] for car in cars) if record_replay else clock,
        "events": sorted(events, key=lambda item: item["time"]),
        "entrants": [{
            "code": car.code, "laps": car.laps, "finish": car.finish, "grid": grid[car.code],
            "stops": car.stops, "pit_lap": car.pit_lap,
            "progress_at_flag": at_flag.get(car.code),
            "progress_at_reference": at_reference.get(car.code, car.position / length)
            if reference_time_s is not None else None,
            "replay": car.replay,
        } for car in order],
    }
