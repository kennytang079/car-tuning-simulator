# rust-core

Performance-critical ODE integration loop, exposed to Python via PyO3.

**Status: Phase 7 (not started).** Do not build this until the Python
scenarios in `python-core/simulator/scenarios/` are working and you've
profiled them to confirm the integration loop is actually the bottleneck
worth optimizing -- premature Rust here adds complexity without payoff.

## Plan when this phase starts

1. Port the acceleration-scenario time-stepping loop from
   `python-core/simulator/scenarios/acceleration.py` into `src/lib.rs`,
   taking the same inputs (engine torque curve, drivetrain, vehicle mass,
   drag coefficients) and returning the same results structure.
2. Expose it as a PyO3 `#[pyfunction]`, built with `maturin develop`.
3. Benchmark: run N random tuning configurations through the pure-Python
   version and the Rust-accelerated version, record wall-clock time for
   each in `docs/BENCHMARKS.md`.
4. Only then wire it into the scenario module as the default backend,
   with the pure-Python version kept as a fallback/reference
   implementation for correctness testing (Rust output should match
   Python output within numerical tolerance -- write that test).
