"""
Suspension model: spring rate, damping, camber, and load transfer.

STATUS: Phase 3 (not yet implemented).

Planned interface:

    @dataclass
    class SuspensionSpec:
        spring_rate_n_per_mm: float
        damping_ratio: float
        static_camber_deg: float
        anti_roll_bar_stiffness: float

        def lateral_load_transfer(self, lateral_g: float, cg_height_m: float,
                                   track_width_m: float, mass_kg: float) -> float:
            '''Weight transferred (N) from inside to outside wheels while cornering.'''

Notes for implementation:
- Load transfer reduces the *combined* grip of the outside+inside tire
  pair versus even loading, because tire grip is a sublinear (not
  linear) function of normal load -- this is the physical reason a
  stiffer/lower car doesn't always corner faster.
- Risk hook: springs stiff enough to reduce wheel travel below the
  expected bump/compression range on a chosen track surface should
  raise a "reduced mechanical grip on rough surfaces" risk flag.
"""

# TODO(Phase 3): implement SuspensionSpec per the spec above.
