"""
Straight-line acceleration scenario: 0-60, quarter mile.

STATUS: Phase 2 (not yet implemented).

Planned approach:
    1. Integrate F_net = F_wheel(rpm, gear) - F_drag(speed) over small
       time steps (e.g. dt = 0.01s) using models.engine + models.drivetrain.
    2. At each step, cap F_wheel by available tire grip
       (mu * normal_load) once models/tires.py exists (Phase 3); until
       then, use a constant placeholder traction limit.
    3. Shift gears when the next gear produces more wheel force than the
       current one at the current speed.
    4. Record time-to-60mph and time/speed at the quarter-mile mark.

This is the natural first target for the Rust rewrite in Phase 7: it's a
tight numerical loop called many times (once per tuning configuration
tested), which is exactly the profile that benefits from a compiled
extension.

Returns (planned): a ResultsBundle with fields like
    zero_to_sixty_s, quarter_mile_s, quarter_mile_trap_speed_mph,
    peak_longitudinal_g, time_series (for plotting in the frontend)
"""

# TODO(Phase 2): implement run_acceleration(vehicle, tune) -> ResultsBundle
