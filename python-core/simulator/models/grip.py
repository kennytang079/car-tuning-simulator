"""Speed-dependent tire capacity on a level surface."""

from bisect import bisect_left
from math import hypot, sqrt

from simulator.constants import GRAVITY_MPS2
from simulator.models.aero import downforce_factor, drag_force_factor
from simulator.models.tires import peak_lateral_force
from simulator.vehicle import VehicleSpec


class GripEnvelope:
    """Tabulate the chassis solution in squared speed for repeated lap queries."""

    def __init__(self, vehicle: VehicleSpec, max_speed_mps: float):
        self.vehicle = vehicle
        self.max_speed_sq = max_speed_mps**2
        self.weight = vehicle.mass_kg * GRAVITY_MPS2
        self.downforce = downforce_factor(vehicle.downforce_coefficient, vehicle.frontal_area_m2)
        self.drag = drag_force_factor(vehicle.drag_coefficient, vehicle.frontal_area_m2, vehicle.downforce_coefficient)
        self.driven_fraction = vehicle.driven_weight_fraction * vehicle.peak_grip_coefficient
        self.step_sq = self.max_speed_sq / 40
        self.lateral_table = []
        self.brake_table = []
        size = 41 if self.downforce else 1
        for i in range(size):
            load = self.normal_load(i * self.step_sq)
            self.lateral_table.append(
                peak_lateral_force(load, vehicle.peak_grip_coefficient, vehicle.chassis) / vehicle.mass_kg
            )
            force, _ = vehicle.brakes.peak_force(load, vehicle.peak_grip_coefficient, vehicle.chassis)
            self.brake_table.append(force / vehicle.mass_kg)

        # At each squared speed, derive the largest curvature the tires
        # can sustain while reserving driven-axle grip to overcome drag.
        self.curvatures = []
        if self.downforce:
            self.curvatures = [self._curvature_limit(i * self.step_sq) for i in range(40, 0, -1)]

    def normal_load(self, speed_sq: float) -> float:
        return self.weight + self.downforce * speed_sq

    def drive_force(self, speed_sq: float) -> float:
        return self.driven_fraction * self.normal_load(speed_sq)

    def _interpolate(self, table: list[float], speed_sq: float) -> float:
        if not self.downforce:
            return table[0]
        index = min(39, int(speed_sq / self.step_sq))
        part = min(1.0, speed_sq / self.step_sq - index)
        return table[index] + part * (table[index + 1] - table[index])

    def lateral_accel(self, speed_sq: float) -> float:
        return self._interpolate(self.lateral_table, speed_sq)

    def brake_decel(self, speed_sq: float) -> float:
        return self._interpolate(self.brake_table, speed_sq)

    def _curvature_limit(self, speed_sq: float) -> float:
        drive_fraction = min(1.0, self.drag * speed_sq / self.drive_force(speed_sq))
        return self.lateral_accel(speed_sq) * sqrt(1 - drive_fraction**2) / speed_sq

    def corner_speed_sq(self, curvature: float) -> float:
        if not curvature:
            return self.max_speed_sq
        if not self.downforce:
            return min(self.max_speed_sq, 1 / hypot(curvature / self.lateral_table[0], self.drag / self.drive_force(0)))
        index = bisect_left(self.curvatures, curvature)
        if index == 0:
            return self.max_speed_sq
        low = (40 - index) * self.step_sq
        high = low + self.step_sq
        for _ in range(11):
            speed_sq = (low + high) / 2
            if self._curvature_limit(speed_sq) >= curvature:
                low = speed_sq
            else:
                high = speed_sq
        return low
