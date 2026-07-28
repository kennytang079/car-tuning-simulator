"""
Aero model: drag and downforce as a function of speed.

STATUS: Phase 5 (not yet implemented).

Planned interface:

    @dataclass
    class AeroSpec:
        drag_coefficient: float
        frontal_area_m2: float
        downforce_coefficient_front: float
        downforce_coefficient_rear: float

        def drag_force(self, speed_mps: float, air_density=1.225) -> float:
            '''F_drag = 0.5 * rho * Cd * A * v^2'''

        def downforce(self, speed_mps: float, air_density=1.225) -> tuple[float, float]:
            '''Returns (front_downforce_n, rear_downforce_n).'''

Notes for implementation:
- Downforce should feed back into models/tires.py as additional normal
  load (increases available grip at high speed) -- wire this in when
  both Phase 3 and Phase 5 are done.
- Aero balance front/rear affects high-speed stability; a rear-light
  aero balance is a natural risk flag ("high-speed instability risk").
"""

# TODO(Phase 5): implement AeroSpec per the spec above.
