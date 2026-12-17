"""Fixed-ratio drivetrain with constant mechanical efficiency."""

from dataclasses import dataclass
from math import isfinite, tau


@dataclass(frozen=True)
class Drivetrain:
    gear_ratios: tuple[float, ...]
    final_drive: float
    drivetrain_efficiency: float
    wheel_radius_m: float

    def __post_init__(self) -> None:
        if not self.gear_ratios or any(
            not isfinite(ratio) or ratio <= 0 for ratio in self.gear_ratios
        ):
            raise ValueError("gear_ratios must contain positive, finite ratios")
        if any(a <= b for a, b in zip(self.gear_ratios, self.gear_ratios[1:])):
            raise ValueError("gear_ratios must be listed from largest to smallest")
        if not isfinite(self.final_drive) or self.final_drive <= 0:
            raise ValueError("final_drive must be positive and finite")
        if not 0 < self.drivetrain_efficiency <= 1:
            raise ValueError("drivetrain_efficiency must be in (0, 1]")
        if not isfinite(self.wheel_radius_m) or self.wheel_radius_m <= 0:
            raise ValueError("wheel_radius_m must be positive and finite")

    def wheel_force(self, engine_torque_nm: float, gear: int) -> float:
        """Requested contact-patch force in newtons, before the grip cap."""
        ratio = self.gear_ratios[gear] * self.final_drive
        return engine_torque_nm * ratio * self.drivetrain_efficiency / self.wheel_radius_m

    def rpm_at_speed(self, speed_mps: float, gear: int) -> float:
        ratio = self.gear_ratios[gear] * self.final_drive
        return speed_mps * 60 * ratio / (tau * self.wheel_radius_m)

    def speed_at_rpm(self, rpm: float, gear: int) -> float:
        ratio = self.gear_ratios[gear] * self.final_drive
        return rpm * tau * self.wheel_radius_m / (60 * ratio)
