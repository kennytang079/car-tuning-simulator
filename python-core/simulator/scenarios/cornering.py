"""
Skid-pad cornering scenario: max sustainable lateral G.

STATUS: Phase 3 (not yet implemented). Depends on models/tires.py and
models/suspension.py.

Planned approach: iteratively solve for the speed at which required
centripetal force (m*v^2/r) equals available combined lateral tire grip
(accounting for load transfer), for a fixed skid-pad radius.
"""

# TODO(Phase 3): implement run_cornering(vehicle, tune, radius_m) -> ResultsBundle
