"""Aerodynamic loads using one reference area and a simple aero polar."""

from simulator.constants import AIR_DENSITY_KG_M3


INDUCED_DRAG_FACTOR = 0.12


def effective_drag_coefficient(base_drag: float, downforce: float) -> float:
    return base_drag + INDUCED_DRAG_FACTOR * downforce**2


def downforce_factor(downforce: float, frontal_area_m2: float) -> float:
    """Return the added vertical load per squared speed."""
    return 0.5 * AIR_DENSITY_KG_M3 * downforce * frontal_area_m2


def drag_force_factor(drag_coefficient: float, frontal_area_m2: float, downforce: float = 0) -> float:
    """Return the coefficient in F_drag = factor × speed² for SI inputs."""
    return 0.5 * AIR_DENSITY_KG_M3 * effective_drag_coefficient(drag_coefficient, downforce) * frontal_area_m2
