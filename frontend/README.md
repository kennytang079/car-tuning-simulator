# frontend

**Status: Phase 10 (not started).**

This directory intentionally does not yet contain a real Vite/React app --
scaffold it for real when Phase 9 (API) has at least `/simulate` working,
so the frontend has something real to call instead of being built against
imagined response shapes.

## Plan when this phase starts

1. `npm create vite@latest . -- --template react-ts`
2. Pages: tuning form (`pages/TunePage.tsx`), results dashboard
   (`pages/ResultsPage.tsx`)
3. Components: `TorqueCurveChart`, `RiskGauge`, `ComparisonTable`
   (before/after tune)
4. Fetch results from the FastAPI `/simulate` endpoint; render charts
   with a lightweight library (e.g. Recharts)
5. Keep state simple (React state / context) -- no need for Redux at
   this project's scale
