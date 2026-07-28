"""
Brake model: torque capacity, bias, and thermal fade.

STATUS: Phase 4 (not yet implemented).

Planned interface:

    @dataclass
    class BrakeSpec:
        max_torque_front_nm: float
        max_torque_rear_nm: float
        bias_front_fraction: float   # e.g. 0.6 = 60% braking force to front
        fade_onset_temp_c: float

        def stopping_force(self, pedal_fraction: float) -> tuple[float, float]:
            '''Returns (front_force_n, rear_force_n) before grip-limiting.'''

Notes for implementation:
- Braking force at each axle is capped by that axle's available tire
  grip (which itself depends on load transfer under braking -- weight
  shifts forward). A bias set too far rearward relative to the dynamic
  weight distribution under braking raises rear-lockup risk; too far
  forward wastes rear grip and lengthens stopping distance.
"""

# TODO(Phase 4): implement BrakeSpec per the spec above.
