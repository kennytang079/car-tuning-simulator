"""Refresh the pinned 2025 qualifying benchmark data from public sources."""

import json
from datetime import datetime, timedelta
from math import cos, radians
from pathlib import Path
from time import sleep
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OPEN_F1 = "https://api.openf1.org/v1"
GEO_REPO = "https://raw.githubusercontent.com/bacinger/f1-circuits/master"

DRIVERS = (
    (12, "ANT", "Kimi Antonelli", "Mercedes"),
    (1, "VER", "Max Verstappen", "Red Bull Racing"),
    (44, "HAM", "Lewis Hamilton", "Ferrari"),
)
# Official 2025 Q3 lap durations are matched against OpenF1's lap records.
TRACKS = {
    "silverstone": ("Silverstone", "gb-1948", 5891, "1277/great-britain", (85.374, 84.892, 85.095)),
    "monza": ("Monza", "it-1922", 5793, "1268/italy", (79.200, 78.792, 79.124)),
    "suzuka": ("Suzuka", "jp-1962", 5807, "1256/japan", (87.555, 86.983, 87.610)),
}


def fetch(url):
    for attempt in range(4):
        try:
            with urlopen(Request(url, headers={"User-Agent": "car-tuning-simulator/0.1"}), timeout=25) as response:
                return response.read()
        except HTTPError as error:
            if error.code not in (429, 502, 503, 504) or attempt == 3:
                raise
            sleep(2 ** attempt)
    raise RuntimeError(f"Fetch failed: {url}")


def openf1(endpoint, **params):
    sleep(0.4)
    return json.loads(fetch(f"{OPEN_F1}/{endpoint}?{urlencode(params)}"))


def process_centerline(coordinates, official_length):
    lon, lat = coordinates[0][:2]
    xy = np.array([
        [radians(x - lon) * cos(radians(lat)) * 6371000, radians(y - lat) * 6371000]
        for x, y, *_ in coordinates
    ])
    if np.linalg.norm(xy[-1] - xy[0]) > 0.1:
        xy = np.vstack([xy, xy[0]])
    distance = np.r_[0, np.cumsum(np.linalg.norm(np.diff(xy, axis=0), axis=1))]
    keep = np.r_[True, np.diff(distance) > 0.01]
    xy, distance = xy[keep], distance[keep]
    if not 0.9 < distance[-1] / official_length < 1.1:
        raise ValueError("Source line does not match the expected Grand Prix circuit length.")
    count = round(official_length / 5)
    grid = np.linspace(0, distance[-1], count, endpoint=False)
    uniform = np.column_stack([np.interp(grid, distance, xy[:, i]) for i in range(2)])
    # Periodic smoothing avoids artificial sharp kinks in the digitized polyline.
    span = np.arange(-5, 6)
    kernel = np.exp(-0.5 * (span / 1.5) ** 2)
    smooth = sum(np.roll(uniform, int(j), axis=0) * weight for j, weight in zip(span, kernel / kernel.sum()))
    smooth = np.vstack([smooth, smooth[0]])
    smooth_dist = np.r_[0, np.cumsum(np.linalg.norm(np.diff(smooth, axis=0), axis=1))]
    scale = official_length / smooth_dist[-1]
    physical = smooth_dist * scale
    grid = np.linspace(0, official_length, count + 1)
    points = np.column_stack([np.interp(grid, physical, smooth[:, i] * scale) for i in range(2)])
    prev, next_ = np.roll(points[:-1], 1, axis=0), np.roll(points[:-1], -1, axis=0)
    a, b = points[:-1] - prev, next_ - points[:-1]
    cross = a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]
    curvature = 2 * cross / (np.linalg.norm(a, axis=1) * np.linalg.norm(b, axis=1) * np.linalg.norm(a + b, axis=1))
    return [[round(x, 2), round(y, 2), round(s, 3), round(k, 7)]
            for (x, y), s, k in zip(points, grid, np.r_[curvature, curvature[0]])]


def telemetry(session_key, driver_number, start, duration):
    rows = openf1("car_data", session_key=session_key, driver_number=driver_number, **{
        "date>": (start - timedelta(seconds=1.5)).isoformat(),
        "date<": (start + timedelta(seconds=duration + 1.5)).isoformat(),
    })
    times = [(datetime.fromisoformat(row["date"]) - start).total_seconds() for row in rows]
    speed_samples = sorted({t: row["speed"] for t, row in zip(times, rows) if row["speed"] is not None}.items())
    times, speed = np.array(speed_samples).T
    if len(times) < 150 or times[0] > 1 or times[-1] < duration - 1 or max(np.diff(times)) > 2:
        raise ValueError(f"Incomplete car telemetry for driver {driver_number} in session {session_key}")
    grid = np.linspace(0, duration, max(2, round(duration / 0.5)) + 1)
    speed = np.interp(grid, times, speed)
    distance = np.r_[0, np.cumsum(np.diff(grid) * (speed[1:] + speed[:-1]) * 0.5 / 3.6)]
    return [[round(t, 3), round(s / distance[-1], 6), round(v, 1)] for t, s, v in zip(grid, distance, speed)]


def main():
    output = ROOT / "data/f1"
    output.mkdir(exist_ok=True)
    for slug, (name, geo_id, length, result_id, official_times) in TRACKS.items():
        geometry = f"{GEO_REPO}/circuits/{geo_id}.geojson"
        feature = json.loads(fetch(geometry))
        if feature.get("type") == "FeatureCollection":
            feature = feature["features"][0]
        points = process_centerline(feature["geometry"]["coordinates"], length)
        sessions = openf1("sessions", year=2025, session_name="Qualifying", circuit_short_name=name)
        session, = sessions
        session_key = session["session_key"]
        rivals = []
        for (number, code, driver, team), duration in zip(DRIVERS, official_times):
            laps = openf1("laps", session_key=session_key, driver_number=number)
            matching = [
                lap for lap in laps
                if lap["lap_duration"] is not None and abs(lap["lap_duration"] - duration) < 0.006
                and lap["date_start"] and not lap["is_pit_out_lap"]
            ]
            if not matching:
                raise ValueError(f"No OpenF1 lap matches {name} {driver} Q3 time {duration}")
            lap = max(matching, key=lambda item: item["lap_number"])
            trace = telemetry(session_key, number, datetime.fromisoformat(lap["date_start"]), duration)
            rivals.append(dict(code=code, name=driver, team=team, number=number, lap_time_s=duration,
                               lap_number=lap["lap_number"], profile=trace))
            print(f"{name} {code}: {duration:.3f} s, {len(trace)} telemetry points", flush=True)
        dataset = dict(name=name, length_m=length, year=2025, session_key=session_key, points=points, rivals=rivals,
                       results_url=f"https://www.formula1.com/en/results/2025/races/{result_id}/qualifying",
                       centerline_url=f"https://github.com/bacinger/f1-circuits/blob/master/circuits/{geo_id}.geojson",
                       telemetry_url=f"{OPEN_F1}/laps?session_key={session_key}")
        (output / f"{slug}.json").write_text(json.dumps(dataset, separators=(",", ":")) + "\n", encoding="utf-8")
    (output / "CIRCUIT-LICENSE.md").write_bytes(fetch(f"{GEO_REPO}/LICENSE.md"))


if __name__ == "__main__":
    main()
