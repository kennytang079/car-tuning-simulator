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
├── frontend/             # React + TypeScript tuning dashboard
├── data/                 # vehicle presets, track definitions, schemas
├── docs/                 # architecture, roadmap, physics references
└── .github/workflows/    # CI (lint, test, build)
```

## Status

Scaffold stage. See ROADMAP.md for what's implemented vs. planned.

## Getting started (Python core only, for now)

```bash
cd python-core
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pytest
```
