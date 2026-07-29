from dataclasses import dataclass
import math

@dataclass
class EngineSpec:
    name: str
    torque_curve_nm: list  # list of (rpm, torque) tuples
    redline_rpm: float
    idle_rpm: float

    def torque_at(self, rpm):
        lowest_rpm = self.torque_curve_nm[0][0]
        highest_rpm = self.torque_curve_nm[-1][0]

        if rpm < lowest_rpm:
            rpm = lowest_rpm
        elif rpm > highest_rpm:
            rpm = highest_rpm
    
        (low_rpm, low_torque), (high_rpm, high_torque) = find_bracket(rpm,self.torque_curve_nm)
        fraction = (rpm - low_rpm) / (high_rpm - low_rpm)
        torque = low_torque + fraction * (high_torque - low_torque)
        return torque
    def power_at(self, rpm):
        torque_nm = self.torque_at(rpm)
        omega = rpm * 2 * math.pi / 60
        return torque_nm * omega / 1000

@dataclass   
class TuningState:
    boost_psi: float = 0.0
    afr: float = 14.7
    ignition_timing_advance_deg: float = 0.0
    
def boosted_torque_at(engine, tune, rpm):
    base_torque = engine.torque_at(rpm)
    boost_multiplier = 1.0 + (tune.boost_psi * 0.07)   # ~7% more torque per psi
    return base_torque * boost_multiplier
def detonation_risk(tune):
    afr_factor = max(0.0, (tune.afr - 12.5) / 5.0)
    boost_factor = max(0.0, tune.boost_psi / 20.0)
    timing_factor = max(0.0, tune.ignition_timing_advance_deg / 15.0)
    raw = afr_factor + boost_factor + timing_factor
    return 1 - math.exp(-raw)

def find_bracket(target_rpm, points):
    for i in range(len(points) - 1):
        low_rpm, low_torque = points[i]
        high_rpm, high_torque = points[i + 1]
        if low_rpm <= target_rpm <= high_rpm:
            return (low_rpm, low_torque), (high_rpm, high_torque)
        

engine = EngineSpec(
    name="2.0L V4",
    torque_curve_nm=[
        (1000, 150),
        (2000, 280),
        (3000, 350),
        (4000, 380),
        (5000, 370),
        (6000, 330),
        (6500, 300),
    ],
    redline_rpm=6800,
    idle_rpm=850,
)



