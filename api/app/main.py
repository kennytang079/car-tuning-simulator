"""
FastAPI service exposing the simulator over HTTP.

STATUS: Phase 9 (not yet implemented beyond this health-check skeleton).
Depends on python-core's scenarios + risk engine being far enough along
to be worth exposing.

Run (once implemented): `uvicorn app.main:app --reload` from the api/ dir.
This assumes python-core is installed (`pip install -e ../python-core`)
so `import simulator` works.
"""

from fastapi import FastAPI

app = FastAPI(title="Car Tuning Simulator API", version="0.1.0")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


# TODO(Phase 9): POST /simulate  -- body: vehicle config + tuning params
#                                    returns: performance + risk report
# TODO(Phase 9): POST /recommend -- body: vehicle config + goal
#                                    returns: recommended tuning params
