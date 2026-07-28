"""
Drivetrain model: gear ratios, final drive, wheel torque/force.

STATUS: Phase 2 (not yet implemented). This file is a spec-in-comments
so the next work session can start immediately.

Planned interface:

    @dataclass
    class Drivetrain:
        gear_ratios: list[float]      # e.g. [3.5, 2.1, 1.4, 1.0, 0.8]
        final_drive: float
        drivetrain_efficiency: float  # e.g. 0.9 for losses in transmission/diff
        wheel_radius_m: float

        def wheel_force(self, engine_torque_nm: float, gear: int) -> float:
            '''Convert engine torque to force at the contact patch (N).'''
            total_ratio = self.gear_ratios[gear] * self.final_drive
            wheel_torque = engine_torque_nm * total_ratio * self.drivetrain_efficiency
            return wheel_torque / self.wheel_radius_m

Notes for implementation:
- Wheel force must be capped by available tire grip (see models/tires.py,
  Phase 3) -- this is what makes launches traction-limited at low speed
  and power-limited at high speed.
- Shift points for the acceleration scenario should pick, at each speed,
  whichever gear produces the highest wheel force (this is the standard
  "optimal shift RPM" problem -- worth documenting the derivation in
  docs/ when implemented, it's a nice interview talking point).
"""

# TODO(Phase 2): implement Drivetrain dataclass per the spec above.
