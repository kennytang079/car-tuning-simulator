# Tuning walkthrough

Run these examples from `python-core/` with the virtual environment active.
The example car is fictional. The engine sweep shows steady-state values at
selected RPMs, and the acceleration scenario estimates a full-throttle run
using those values. The knock severity index is a model heuristic with no
calibration to a real engine.

## 1. See what boost does to the engine curve

```bash
python -m simulator engine --afr 12.5
python -m simulator engine --boost 8 --afr 12.5
python -m simulator engine --boost 8 --afr 14.7 --timing 5
```

The model interpolates between RPM points, then multiplies torque by
`1 + 0.07 × boost_psi`. At 4,000 RPM, 8 psi raises torque from 380.0 to
592.8 Nm and power from 159.2 to 248.3 kW. Power also depends on engine
speed. The base curve produces more power at 6,000 RPM than at 4,000 RPM
even though torque has fallen.

The risk report uses a separate formula. At 8 psi, changing AFR from 12.5
to 14.7 and adding 5 degrees of timing raises the index from 33% to 69%.
Torque and power stay identical because this version uses AFR and timing
only in the knock heuristic. The CLI defaults to AFR 14.7, so pass
`--afr 12.5` explicitly to reproduce the controlled comparisons.

## 2. Follow a launch one step at a time

```bash
python -m simulator acceleration --boost 8 --afr 12.5 --trace boosted.csv
```

1. Read mass, engine curve, gearing, grip, and drag from the
   [vehicle preset](../data/vehicles/example_sports_car.yaml).
2. Compute engine RPM from vehicle speed and the current gearing. In first
   gear, a simplified slipping-clutch launch holds a floor of 2,500 RPM.
3. Interpolate engine torque and convert it into requested wheel force.
   The calculation multiplies torque by gear ratio, final drive, and
   efficiency, then divides by wheel radius. The scenario upshifts
   when the next gear supplies more requested force or the current gear
   hits redline.
4. Cap that force at `grip coefficient × driven weight fraction × mass × g`.
   At launch, the 8 psi tune requests about 18.3 kN. The tires transmit
   about 9.0 kN under the preset's assumptions.
5. Subtract aerodynamic drag, which grows with speed squared, and divide
   by mass. At launch, 9.0 kN on 1,450 kg gives about 6.18 m/s². Over the
   first 0.01 s step, speed rises from 0 to about 0.062 m/s.
6. Advance speed and distance. Interpolate the crossing time at 60 mph
   and the time and speed at 402.336 m. The run ends at the quarter mile
   or after 60 seconds.

In the CSV, `wheel_force_n` is the requested force and `grip_limit_n` is
the ceiling. When the first exceeds the second, more torque cannot
increase tire force at that point. Watch `gear` and `rpm` together to find
the shifts, and `drag_force_n` to see the growing high-speed load.

## 3. Change one setting at a time

```bash
python -m simulator acceleration --afr 12.5
python -m simulator acceleration --afr 12.5 --boost 8
python -m simulator acceleration --afr 12.5 --boost 8 --grip 1.25
python -m simulator acceleration --afr 12.5 --boost 8 --final-drive 4.3
```

| Setting | 0–60 mph | Quarter mile | Finish speed |
| --- | ---: | ---: | ---: |
| Base preset | 4.61 s | 13.06 s | 111.55 mph |
| 8 psi boost | 4.39 s | 12.11 s | 128.40 mph |
| 8 psi, grip 1.25 | 3.68 s | 11.54 s | 129.45 mph |
| 8 psi, final drive 4.30 | 4.39 s | 12.09 s | 128.26 mph |

- **Tweak grip for the launch.** Comparing the two 8 psi runs at the same
  gearing, grip 1.25 saves 0.71 s to 60 mph.
- **Tweak boost for the pull after the launch.** At the preset's grip,
  adding 8 psi saves 0.22 s to 60 mph and 0.95 s over the quarter mile.
- **Check shift speeds when changing final drive.** Going from 3.90 to
  4.30 moves the first upshift from 38.52 to 34.97 mph. The run stays on
  the grip cap through 60 mph in both cases, so the 0–60 times match.
- **Use AFR and timing to explore the risk model.** At the same boost,
  they move the index while leaving acceleration fixed.

For mass, drag, gear spacing, or launch RPM, copy the YAML preset, edit
one field, and pass it with `--vehicle path/to/preset.yaml`. Both CLI
commands accept a vehicle preset so you can inspect the same engine curve
you run in the quarter mile.

The acceleration model assumes full throttle, a flat road, fixed
driven-axle load, fixed air density, instantaneous shifts, and linear
boost response. Simulated finish speed is the speed at 402.336 m.

## 4. Run past the quarter mile to measure top speed

```bash
python -m simulator acceleration --boost 4 --afr 12.5 --top-speed
python -m simulator acceleration --boost 8 --afr 12.5 --final-drive 3.5 --top-speed
```

The 120-second run keeps the quarter-mile split and reports the fastest
speed reached. With 4 psi and a 3.90 final drive, changing fifth gear
from 0.80 to 0.72 raises the modeled redline ceiling from 168.48 to
187.20 mph. The example car reaches its new ceiling in about 79.5 seconds.

With 8 psi and a 3.50 final drive, the car reaches 198.38 mph in the
same run. Fifth gear could reach 208.60 mph at redline, but at about
198 mph aerodynamic drag nearly balances wheel force. The limit depends
on both the gearing and the force the engine can supply at that speed.

## 5. Compare braking and cornering in the pit wall

In **Braking**, set the entry speed and front brake bias. The model
transfers load forward and increases fixed-ratio brake force until the
first axle reaches its grip limit or the brake hardware reaches capacity.
At 60 mph, the preset stops in 40.6 m with 62% front bias. With 74% front
bias it stops in 37.6 m and becomes front-limited. An even more
front-biased setup leaves more rear grip unused.

In **Cornering**, the two graphs show maximum speed by radius and the
percentage of available lateral grip needed to take each radius at 60 mph.
At 65 m, the preset reaches 57.2 mph. Changing the grip coefficient from
1.05 to 1.25 raises that to 62.1 mph. Weight affects both graphs through
tire load sensitivity. Brake bias affects the braking run. The skidpad
test assumes steady speed and zero brake application.

These models use a flat surface and simplified load transfer. Brake
temperature, ABS modulation, and combined braking and turning are outside
the scope of these standalone tests. Both tests use speed-dependent aero
loads when the downforce coefficient is above zero.

## 6. Compare a flying lap

Open **Lap** to run the fictional 3.421 km Switchback GP circuit. Click
the map or move the lap-distance slider to inspect the same location
on the map, speed trace, and cumulative time delta. The colors show the
dominant activity at each point. A negative time delta means your setup
reached that point sooner than the reference.

The preset runs **1:39.987**. Changing only tire grip from 1.05 to 1.25
gives **1:34.621**, a gain of about 5.37 seconds. Select **Pin current
lap** to compare your next change against that setup. Select **Use
preset** to restore the original reference. The sector table compares
three equal-distance portions of the circuit.

The model limits speed using the fixed centerline radius, then works
backward through braking zones and forward through acceleration zones.
It reuses the engine, gearing, brake bias, load-sensitive tire grip, and
drag models. It reduces longitudinal tire grip as lateral demand rises.
Start and finish speeds match in the flying lap. The separate brake
entry speed and skidpad radius controls apply to their own tests. The lap
uses the geometry in the [track preset](../data/tracks/switchback_gp.yaml).

## 7. Race and find where the gap opens

Select **Race** for a grid-start sprint against the three benchmarks.
Choose the race distance and whether our car stops once or stays out.
Cars launch from rest in clean-lap pace order. When a car catches traffic,
it follows until the model finds room for a pass. Tires lose grip with
distance, and a pit stop trades track time for fresh mediums. Rival
strategy uses one modeled stop from three laps upward. The pit path,
service durations, wear rates, and launch behavior are simulation
assumptions. Race events show actual transitions from the simulated run.

**Where we lose time** compares a clean, fresh-tire flying lap against
the selected rival. It ranks equal-distance windows by time lost.
Select a window to highlight it on the map. The phase label describes
what our car was doing through most of the loss in that window.

**Setup changes to try** reruns the current setup with one change at a
time. The savings are clean-lap estimates and are not additive.
For the example preset, increasing grip from 1.05 to 1.15 saves about
5.42 s at Silverstone, 4.04 s at Monza, 5.76 s at Suzuka, and 2.91 s at
Switchback GP. At Monza, moving front bias from 62% to 67% saves
about 0.78 s. The boost result includes the change in the simulated knock index.

## 8. Auto-tune the four circuits

In **Race**, choose a race distance and starting pit plan, then select
**Auto-tune four circuits**. Each circuit gets its own setup. The default
search considers weight down to 1,050 kg, tire grip up to 1.65, boost up
to 14 psi, and combinations of brake bias, final drive, and up to 25%
lower base drag. It also searches downforce settings from zero to the
configured maximum, which defaults to 3. The tuner always includes the
starting setup and carries its AFR and ignition timing through the trials.

Under **Drivetrain & aero**, **Downforce coefficient** controls the tire
load added by the aero package. At a fixed coefficient, twice the speed
gives four times the downforce and drag. The model uses frontal area as
the reference area and adds `0.12 × |Cl|²` to the base drag coefficient.
The factor `0.12` is a simulator assumption. Higher downforce helps
high-speed braking and cornering, while induced drag reduces straight-line
speed. [NASA lift equation](https://www1.grc.nasa.gov/beginners-guide-to-aeronautics/lift-equation/),
[NASA drag equation](https://www1.grc.nasa.gov/beginners-guide-to-aeronautics/drag-equation/),
[NASA induced drag](https://www1.grc.nasa.gov/beginners-guide-to-aeronautics/induced-drag-coefficient/).

The search screens combinations by flying-lap speed, then reruns the
finalists and the starting car in traffic. It compares staying out with
each one-stop window before the final lap. Each run is scored by how far
our car gets by the starting race's checkered-flag time. Finish position
and finishing time break ties. Using the same race clock makes comparisons
independent of changes to the simulated leader's finish time. The race
replay still shows each run's actual classification.

The results show saved clean-lap time, the remaining gap to the fastest
benchmark, the comparison at the shared race clock, and each aero
package's downforce and added drag at 120 mph. The tuner automatically
loads the setup and pit plan from the recorded circuit where our car gets
closest. The browser saves those settings locally and keeps the original
vehicle preset available for comparison. Replay the starting or tuned
races, or select another circuit and use **Load this setup**. The car modification list
reports the clean-lap effect of reverting each change in isolation
from the tuned setup. The effects overlap and should not be added.
