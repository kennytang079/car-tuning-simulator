"""Load the inputs consumed by the engine and acceleration models."""

from dataclasses import dataclass
from math import isfinite
from pathlib import Path

import yaml

from simulator.models.brakes import BrakeSpec
from simulator.models.drivetrain import Drivetrain
from simulator.models.engine import EngineSpec
from simulator.models.suspension import ChassisSpec

EXAMPLE_VEHICLE = Path(__file__).resolve().parents[2] / "data/vehicles/example_sports_car.yaml"


@dataclass(frozen=True)
class VehicleSpec:
    name: str
    mass_kg: float
    engine: EngineSpec
    drivetrain: Drivetrain
    launch_rpm: float
    driven_weight_fraction: float
    peak_grip_coefficient: float
    drag_coefficient: float
    frontal_area_m2: float
    chassis: ChassisSpec = ChassisSpec()
    brakes: BrakeSpec = BrakeSpec()
    downforce_coefficient: float = 0.0

    def __post_init__(self) -> None:
        if not 0 < self.engine.idle_rpm <= self.launch_rpm <= self.engine.redline_rpm:
            raise ValueError("launch_rpm must be between idle and redline")
        if not 0 < self.driven_weight_fraction <= 1:
            raise ValueError("driven_weight_fraction must be in (0, 1]")
        for key in ("mass_kg", "peak_grip_coefficient", "frontal_area_m2"):
            value = getattr(self, key)
            if not isfinite(value) or value <= 0:
                raise ValueError(f"{key} must be positive and finite")
        if not isfinite(self.drag_coefficient) or self.drag_coefficient < 0:
            raise ValueError("drag_coefficient must be nonnegative and finite")
        if not isfinite(self.downforce_coefficient) or self.downforce_coefficient < 0:
            raise ValueError("downforce_coefficient must be nonnegative and finite")


def load_vehicle(path: Path) -> VehicleSpec:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        engine_data = data["engine"]
        curve = [
            (_number(rpm, "torque curve RPM"), _number(torque, "torque curve Nm"))
            for rpm, torque in engine_data["torque_curve_nm"]
        ]
        if len(curve) < 2 or any(rpm < 0 or torque < 0 for rpm, torque in curve):
            raise ValueError("torque_curve_nm needs at least two nonnegative RPM/torque pairs")
        if any(a[0] >= b[0] for a, b in zip(curve, curve[1:])):
            raise ValueError("torque curve RPM points must be strictly increasing")
        engine = EngineSpec(
            name=engine_data["name"],
            torque_curve_nm=curve,
            redline_rpm=_number(engine_data["redline_rpm"], "redline_rpm"),
            idle_rpm=_number(engine_data["idle_rpm"], "idle_rpm"),
        )
        drive = data["drivetrain"]
        drivetrain = Drivetrain(
            gear_ratios=tuple(_number(ratio, "gear ratio") for ratio in drive["gear_ratios"]),
            final_drive=_number(drive["final_drive"], "final_drive"),
            drivetrain_efficiency=_number(drive["drivetrain_efficiency"], "drivetrain_efficiency"),
            wheel_radius_m=_number(drive["wheel_radius_m"], "wheel_radius_m"),
        )
        chassis_data = data.get("chassis", {})
        brake_data = data.get("brakes", {})
        return VehicleSpec(
            name=data["name"],
            mass_kg=_number(data["mass_kg"], "mass_kg"),
            engine=engine,
            drivetrain=drivetrain,
            launch_rpm=_number(
                drive.get("launch_rpm", min(engine.redline_rpm, max(2500, engine.idle_rpm))),
                "launch_rpm",
            ),
            driven_weight_fraction=_number(drive.get("driven_weight_fraction", 0.60), "driven_weight_fraction"),
            peak_grip_coefficient=_number(data["tires"]["peak_grip_coefficient"], "peak_grip_coefficient"),
            drag_coefficient=_number(data["aero"]["drag_coefficient"], "drag_coefficient"),
            downforce_coefficient=_number(data["aero"].get("downforce_coefficient", 0), "downforce_coefficient"),
            frontal_area_m2=_number(data["aero"]["frontal_area_m2"], "frontal_area_m2"),
            chassis=ChassisSpec(**{
                key: _number(value, key) for key, value in chassis_data.items()
            }),
            brakes=BrakeSpec(
                bias_front_fraction=_number(brake_data.get("bias_front_fraction", 0.62), "bias_front_fraction"),
                max_force_n=_number(brake_data.get("max_force_n", 18_000), "max_force_n"),
            ),
        )
    except (OSError, yaml.YAMLError, KeyError, TypeError, ValueError) as exc:
        raise ValueError(f"Invalid vehicle preset {path}: {exc}") from exc


def _number(value: object, key: str) -> float:
    if type(value) not in (int, float) or not isfinite(value):
        raise ValueError(f"{key} must be a finite number")
    return float(value)
