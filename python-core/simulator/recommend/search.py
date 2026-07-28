"""
Recommendation engine: search tuning parameter space toward a goal while
respecting risk constraints.

STATUS: Phase 8 (not yet implemented). Depends on scenarios + risk engine
being complete enough to be meaningful.

Planned approach (start simple, do not over-engineer):
    1. Define a bounded parameter space (e.g. boost_psi in [0, 20], afr in
       [11, 15.5], timing in [-5, 20]).
    2. Grid search (coarse) or random search over that space.
    3. For each candidate tune: run the relevant scenario(s), compute the
       risk report, and reject candidates above a max acceptable risk
       threshold.
    4. Among remaining candidates, pick the one that best satisfies the
       stated goal (e.g. lowest 0-60 time).
    5. Only reach for gradient-based / Bayesian optimization if grid
       search is demonstrably too slow -- premature optimization here
       adds complexity without resume value until the simpler version is
       working end-to-end.

Function signature (planned):

    def recommend(vehicle, goal: str, max_risk: float = 0.4) -> TuningState:
        ...
"""

# TODO(Phase 8): implement recommend() per the spec above.
