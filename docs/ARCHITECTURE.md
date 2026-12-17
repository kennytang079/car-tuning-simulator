# Architecture

## What runs today

```mermaid
flowchart LR
    YAML["Vehicle YAML"] --> Spec["VehicleSpec"]
    CLI["CLI flags"] --> Tune["TuningState"]
    Spec --> Engine["Engine curve"]
    Tune --> Engine
    Engine --> Drive["Drivetrain"]
    Drive --> Accel["Acceleration scenario"]
    Spec -->|"grip, drag, mass"| Accel
    Accel --> Output["Metrics and telemetry CSV"]
    Tune --> Risk["Engine knock severity"]
    Spec -->|"bias, axle load, grip"| Brake["Braking scenario"]
    Spec -->|"radius, lateral transfer, grip"| Corner["Cornering scenario"]
    Accel --> API["FastAPI simulation results"]
    Engine --> API
    Risk --> API
    Brake --> API
    Corner --> API
    API --> Dashboard["Pit wall dashboard"]
```

[`vehicle.py`](../python-core/simulator/vehicle.py) reads the preset. The
physics in [`engine.py`](../python-core/simulator/models/engine.py) and
[`drivetrain.py`](../python-core/simulator/models/drivetrain.py) can be called
independently. [`acceleration.py`](../python-core/simulator/scenarios/acceleration.py)
owns the time loop. The [CLI](../python-core/simulator/__main__.py) applies
overrides, calls the simulation and the [risk report](../python-core/simulator/risk/scoring.py),
and formats the output. See the [tuning walkthrough](TUNING.md) to follow
one time step and rerun the comparisons.

## Design goals

1. **Separation of concerns.** Physics models, scenario runners, risk
   scoring, API, and UI are separate layers. Each should be testable
   without the others running.
2. **Explainable, not just numeric.** The risk engine should always be able
   to say *why* a tune is risky, not just output a score.
3. **Swappable fidelity.** Start with simplified formulas; each model
   (engine, tires, suspension) should be replaceable with a higher-fidelity
   version later without touching the scenario/risk layers.

## Planned data flow

```
 Vehicle config (JSON/YAML)        Tuning parameters (user input)
            │                                  │
            └───────────────┬──────────────────┘
                             ▼
                     VehicleModel (Python)
              engine + drivetrain + tires + suspension + aero + brakes
                             │
              ┌──────────────┼───────────────┐
              ▼              ▼               ▼
       Acceleration     Cornering        Braking / Endurance
        scenario         scenario           scenarios
       (Rust-accelerated ODE integration loop, called from Python)
              │              │               │
              └──────────────┼───────────────┘
                             ▼
                       Results bundle
                (lap-relevant metrics, stress values)
                             │
                             ▼
                        Risk engine
        (per-subsystem risk rules -> aggregated report with explanations)
                             │
                             ▼
                  Recommendation engine (optional)
             (search over safe parameter space toward a goal)
                             │
                             ▼
                    FastAPI /simulate, /recommend
                             │
                             ▼
                   React dashboard (charts, forms)
```

## Why Rust for the core loop (Phase 7)

The scenario simulations (acceleration, cornering) integrate the vehicle's
equations of motion over small time steps. This is the only part of the
system that's actually performance-sensitive — everything else (API,
risk scoring) is I/O- or logic-bound, not compute-bound. Pulling *only*
this loop into Rust (via PyO3) keeps the rest of the codebase simple
Python while demonstrating real cross-language FFI work. Don't rewrite
more than this in Rust — a project that's 90% Rust for no reason is a
red flag, not a resume boost; the point is *targeted* optimization.

## Why simplified physics first

A full Pacejka tire model or a CFD-accurate aero model is a PhD topic.
The goal here is directionally correct, well-documented approximations:
e.g. a simplified Pacejka "magic formula" for tire slip, a lookup-table
torque curve for the engine, and an aero model with forces proportional
to speed squared and an induced drag penalty proportional to the square
of the downforce coefficient. Each
model file should have a comment block citing the simplification and what
a more accurate version would need.

## Risk engine philosophy

Risk rules are intentionally kept as separate, individually testable
functions (e.g. `detonation_risk(boost, afr, timing)`) rather than one
large scoring function. This mirrors how a real safety-analysis system
would be structured, and makes it easy to add new risk rules later
without touching existing ones.

## Module boundaries (Python core)

- `simulator/models/` — pure functions/classes describing physical
  behavior. No knowledge of scenarios, risk, or I/O.
- `simulator/scenarios/` — orchestrate models over time to produce a
  results bundle. No knowledge of risk or API.
- `simulator/risk/` — consume a results bundle + tuning params, produce a
  risk report. No knowledge of how the simulation was run.
- `simulator/recommend/` — consume scenarios + risk as black boxes to
  search parameter space. Should not need to know their internals.

Keeping these boundaries strict is what makes the Rust rewrite (Phase 7)
and the API wrapper (Phase 9) low-risk changes later.
