# Tuning dashboard

The dashboard is served by the FastAPI application. Follow the
[project setup](../README.md#run-the-dashboard) to start it.

The form starts with the example vehicle preset. A simulation request
runs the Python core and returns a flying lap, both straight-line traces,
an engine curve, a braking trace, and a corner-radius sweep. The paired
charts share a cursor, and the preset
trace stays available as a comparison when you change the car's specs.

The dashboard uses browser JavaScript and Canvas and requires no build
step.
