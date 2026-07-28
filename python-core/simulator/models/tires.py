"""
Tire model: slip angle -> lateral force (simplified "magic formula").

STATUS: Phase 3 (not yet implemented).

Planned interface:

    @dataclass
    class TireSpec:
        peak_grip_coefficient: float   # mu, e.g. 1.1 for sticky sport tires
        stiffness_factor: float        # B in the Pacejka formula
        shape_factor: float            # C
        peak_factor: float             # D  (often = mu * normal_load)
        curvature_factor: float        # E

        def lateral_force(self, slip_angle_deg: float, normal_load_n: float) -> float:
            '''
            Simplified Pacejka "magic formula":
                F_y = D * sin(C * atan(B*slip - E*(B*slip - atan(B*slip))))
            Returns lateral force in Newtons.
            '''

Notes for implementation:
- Reference: Pacejka, "Tyre and Vehicle Dynamics" -- cite the specific
  simplified formula used in a docstring so future-you (or an
  interviewer) can trace where it came from.
- Tire temperature and pressure should modulate peak_grip_coefficient in
  a later iteration -- this is a natural "v2" extension worth calling
  out explicitly rather than baking in from day one.
- Uneven camber wear risk (for the risk engine) hooks off of the
  difference between static camber and the camber that maximizes
  lateral force for a given normal load.
"""

# TODO(Phase 3): implement TireSpec per the spec above.
