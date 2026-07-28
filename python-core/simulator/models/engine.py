from dataclasses import dataclass
import math

@dataclass
class EngineSpec:
    name: str
    torque_curve_nm: list  # list of (rpm, torque) tuples
    redline_rpm: float
    idle_rpm: float

    def torque_at(self, rpm):
        if rpm < self.idle_rpm:
            rpm = self.idle_rpm
        elif rpm > self.redline_rpm:
            rpm = self.redline_rpm
    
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
    name="Test Engine",
    torque_curve_nm=[(1000, 150), (2000, 280), (3000, 350), (4000, 380), (5000, 370)],
    redline_rpm=5000,
    idle_rpm=1000,
)

safe = TuningState(boost_psi=0, afr=13.0, ignition_timing_advance_deg=0)
risky = TuningState(boost_psi=18, afr=15.5, ignition_timing_advance_deg=14)
print(detonation_risk(safe))
print(detonation_risk(risky))

