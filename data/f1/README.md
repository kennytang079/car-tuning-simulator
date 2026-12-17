# Formula 1 benchmark data

Each JSON file contains a projected circuit centerline and three replay
profiles from 2025 Q3. The dashboard reads these local snapshots without
calling external services. To refresh from the repository root, run
`python scripts/import_f1_benchmarks.py` with the Python core dependencies
installed and internet access.

- [Silverstone qualifying results](https://www.formula1.com/en/results/2025/races/1277/great-britain/qualifying)
- [Monza qualifying results](https://www.formula1.com/en/results/2025/races/1268/italy/qualifying)
- [Suzuka qualifying results](https://www.formula1.com/en/results/2025/races/1256/japan/qualifying)
- [OpenF1 data documentation](https://openf1.org/)
- [Circuit geometry and license](https://github.com/bacinger/f1-circuits)

The importer matches each official Q3 time to an OpenF1 lap record.
It samples the corresponding car-speed telemetry at approximately 0.5 s
intervals, then integrates and normalizes the distance. Race markers use
distance along the centerline. The JSON stores elapsed seconds, lap
fraction, and recorded-speed interpolation in km/h for each sample.

The centerlines are unofficial map traces smoothed at roughly 5 m
intervals and scaled to the published circuit lengths. They approximate
track curvature and use no elevation data. The license notice for the
derived centerlines is in [CIRCUIT-LICENSE.md](CIRCUIT-LICENSE.md).

The four-car race starts from a staggered, pace-ordered grid. Recorded
qualifying traces provide the rivals' target speed profiles. The simulator
then models launch and reaction time, traffic and passing, distance-based
tire degradation, and an approximate pit lane with a speed limit and
stationary tire change. Once the leader completes the distance, other
cars are classified at their next timing-line crossing. It assumes clean
weather and does not include collisions, fuel changes, or real team pit strategy.
For fictional Switchback GP, a single generic open-wheel
physics model is retimed by the median of each driver's measured-to-model
lap ratios across the three real tracks. The resulting laps are estimates.
