# Car Tuning Simulator & Risk Analyzer

A physics-based simulator for tuning a sports car (engine, suspension, aero,
brakes, tires) that runs virtual test scenarios, scores performance, and
flags safety/reliability risks introduced by each tuning choice.

This is a multi-language, multi-phase resume project. It is **not** meant to
be built in a day — see [`docs/ROADMAP.md`](docs/ROADMAP.md) for the phased
plan and [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for design rationale.

## Why this project

Most "car simulator" toy projects are a single script with hardcoded numbers.
This one is designed to demonstrate:

- **Numerical modeling** — real vehicle dynamics equations (torque curves,
  tire slip, load transfer), not arbitrary constants.
- **Cross-language engineering** — a Python orchestration layer with a
  compiled Rust extension for the performance-critical integration loop.
- **Systems design** — clean separation between simulation, risk analysis,
  API, and UI, each independently testable.
- **Applied risk modeling** — turning tuning parameters into quantified
  failure probabilities and safety margins, with explanations.

## Repo layout

```
car-tuning-simulator/
├── python-core/        # Vehicle physics models, scenarios, risk engine
│   ├── simulator/
│   │   ├── models/     # engine, tires, suspension, aero, brakes, vehicle
│   │   ├── scenarios/  # acceleration, cornering, braking, endurance runs
│   │   ├── risk/       # risk scoring + explanations
│   │   └── recommend/  # tuning search / recommendation engine
│   └── tests/
├── rust-core/           # PyO3 extension: fast ODE integration loop
├── api/                 # FastAPI service exposing simulation as REST
├── frontend/             # Browser-based tuning dashboard
├── data/                 # vehicle presets, track definitions, schemas
├── docs/                 # architecture, roadmap, physics references
└── .github/workflows/    # CI (lint, test, build)
```

## Status

The Python CLI runs an engine torque and power sweep and a full-throttle
quarter mile, with an option to continue for a top-speed test. It prints
an engine knock severity index and can export acceleration telemetry to
CSV. The dashboard also runs fixed-bias braking, steady-state cornering,
and a full flying lap with editable vehicle specs and interactive charts. See the [tuning walkthrough](docs/TUNING.md)
for controlled comparisons, [architecture](docs/ARCHITECTURE.md) for the
model flow, and the [roadmap](docs/ROADMAP.md) for the remaining scenarios.

## Run the dashboard

From the repository root with the virtual environment active, install the
Python dependencies and start the local dashboard.

```bash
python -m pip install -r python-core/requirements.txt -r api/requirements.txt
python -m uvicorn api.app.main:app --app-dir python-core --host 127.0.0.1 --port 8765
```

Open the [pit wall dashboard](http://127.0.0.1:8765). Edit the car weight,
tire grip, brake bias, or other specs and select **Run simulations**.
The dashed preset trace lets you compare your changes. Switch between
**Race**, **Lap**, **Braking**, **Cornering**, **Quarter mile**, **Top speed**,
and **Engine**. **Race** uses 2025 qualifying telemetry at Silverstone,
Monza, and Suzuka, with estimated rivals on Switchback GP. It starts from
a grid and models passes, tire wear, and pit stops. The race view highlights
the biggest time-loss zones and tests one setup change at a time. Use
**Auto-tune four circuits** to compare the starting races with the best
setup, downforce, and pit plan found for each track. The tuner applies
the setup that gets closest on a circuit with recorded telemetry. In **Lap**,
click the track or scrub by distance to inspect
braking zones, corners, and acceleration. Pin a lap to use a tuned setup
as the reference for the next run.

## Getting started with the Python CLI

```bash
cd python-core
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pytest
python -m simulator engine --boost 8 --afr 12.5
python -m simulator acceleration --boost 8 --afr 12.5 --trace run.csv
python -m simulator acceleration --boost 4 --afr 12.5 --top-speed
```
