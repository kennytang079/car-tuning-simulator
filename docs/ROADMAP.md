# Roadmap

Each phase should end with something that runs and has tests — resist the
urge to build everything at once. Commit at the end of each phase; that
commit history is itself part of the resume story.

## Phase 0 — Foundations (this scaffold)
- [x] Repo structure
- [x] README, architecture doc, roadmap
- [ ] Set up virtualenv + requirements.txt
- [ ] Set up pytest + CI skeleton (lint + test on push)

## Phase 1 — Engine model (Python)
- [ ] `models/engine.py`: torque curve as a function of RPM (interpolated
      from a data table), naturally aspirated baseline
- [ ] Add forced induction: boost pressure -> torque multiplier, with a
      simple knock/detonation risk function (AFR + boost + timing)
- [ ] Unit tests: known torque curve shapes, boundary conditions (idle,
      redline)
- [ ] CLI entry point: `python -m simulator engine --boost 8 --afr 12.5`
      prints a torque/HP curve and a risk flag

**Learning goal:** naturally aspirated vs. forced induction power curves,
why lean AFR + high boost = detonation risk.

## Phase 2 — Drivetrain + straight-line performance
- [ ] `models/drivetrain.py`: gear ratios, final drive, wheel torque
- [ ] `scenarios/acceleration.py`: integrate F = ma over time using engine
      torque curve, tire grip limit, aero drag -> produces 0-60, 1/4 mile
- [ ] Tests against a rough real-world reference car (e.g. published 0-60)
      to sanity check the model, with documented tolerance

**Learning goal:** why traction-limited launches behave differently from
power-limited top speed.

## Phase 3 — Tires + suspension + cornering
- [ ] `models/tires.py`: simplified Pacejka "magic formula" slip-angle vs.
      lateral force curve
- [ ] `models/suspension.py`: spring rate, damping, camber -> effective
      grip and load transfer during cornering
- [ ] `scenarios/cornering.py`: skid-pad max lateral G simulation
- [ ] Risk hooks: excessive camber -> uneven wear risk, too-stiff springs
      -> reduced mechanical grip on bumpy surfaces

**Learning goal:** slip angles, understeer vs. oversteer, load transfer.

## Phase 4 — Brakes + braking scenario
- [ ] `models/brakes.py`: brake torque, bias front/rear, fade under heat
- [ ] `scenarios/braking.py`: 60-0 distance, brake bias lockup risk under
      wet/dry conditions

## Phase 5 — Aero
- [ ] `models/aero.py`: drag coefficient, downforce vs. speed, balance
      front/rear
- [ ] Integrate into acceleration (drag) and cornering (downforce) scenarios

## Phase 6 — Risk engine (cross-cutting)
- [ ] `risk/scoring.py`: aggregate risk from all subsystems into a single
      report — each risk item has a cause, a magnitude, and a suggested fix
- [ ] `risk/explain.py`: human-readable explanations, not just numbers
- [ ] Tests: known-bad tunes should trigger known risk flags

**Learning goal:** how to translate a physical model into a decision-support
tool, not just a number generator.

## Phase 7 — Rust performance core
- [ ] Identify the actual hot loop (likely the ODE integration in
      acceleration/cornering scenarios)
- [ ] Rewrite it in Rust, expose via PyO3
- [ ] Benchmark Python-only vs. Rust-accelerated version, document the
      speedup in `docs/BENCHMARKS.md`
- [ ] This step is optional-but-recommended for resume weight; do it once
      Phases 1-6 are solid, not before

## Phase 8 — Recommendation engine
- [ ] `recommend/search.py`: given a goal ("minimize lap time" /
      "maximize safety margin"), grid or gradient search over the safe
      parameter space
- [ ] Must respect risk constraints (e.g. won't recommend a tune with
      detonation risk above threshold)

## Phase 9 — API layer (FastAPI)
- [ ] `/simulate` endpoint: takes vehicle + tuning params, returns
      performance + risk report
- [ ] `/recommend` endpoint
- [ ] Persist run history (SQLite to start)

## Phase 10 — Frontend dashboard (React + TS)
- [ ] Form for tuning parameters
- [ ] Charts: torque curve, risk gauges, before/after comparison
- [ ] Call the API, render results

## Phase 11 — Polish for resume
- [ ] Architecture diagram (docs/ARCHITECTURE.md already has a text version
      — render it visually)
- [ ] Record a short demo GIF/video
- [ ] Write up the hardest bug you hit and how you solved it — good
      interview material
- [ ] Deploy a live demo (Fly.io / Render / Vercel for frontend)

---

## Suggested pace

This is intentionally paced for a side project: roughly one phase every
1-2 weeks depending on availability. Phases 1-6 are the intellectual core
and worth doing carefully. Phase 7 (Rust) and Phase 10 (frontend) are the
biggest resume signal boosts once the core is solid.
