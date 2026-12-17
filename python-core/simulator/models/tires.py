"""Load-sensitive peak tire force for the braking and skidpad scenarios."""

from simulator.models.suspension import ChassisSpec

REFERENCE_TIRE_LOAD_N = 3500.0
LOAD_SENSITIVITY_EXPONENT = 0.10


def peak_tire_force(normal_load_n: float, grip_coefficient: float) -> float:
    """At the reference load, peak force equals the grip coefficient times load."""
    load_ratio = max(0.0, normal_load_n) / REFERENCE_TIRE_LOAD_N
    return grip_coefficient * REFERENCE_TIRE_LOAD_N * load_ratio ** (1 - LOAD_SENSITIVITY_EXPONENT)


def peak_lateral_force(normal_load_n: float, grip: float, chassis: ChassisSpec) -> float:
    """Solve for the four tires' combined capacity with lateral load transfer."""
    front = chassis.front_weight_fraction
    low, high = 0.0, normal_load_n * chassis.track_width_m / (2 * chassis.cg_height_m)
    for _ in range(48):
        force = (low + high) / 2
        sides = chassis.lateral_side_loads(normal_load_n, force)
        available = sum(peak_tire_force(side * fraction, grip) for side in sides
                        for fraction in (front, 1 - front))
        if force <= available:
            low = force
        else:
            high = force
    return low
