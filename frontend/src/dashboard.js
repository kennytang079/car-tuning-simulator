import { LineChart, nearest } from "./charts.js";
import { format, lapDelta, views } from "./telemetry-views.js";
import { TrackMap } from "./track-map.js";
import { RaceDashboard } from "./race-dashboard.js";

const form = document.getElementById("setup-form");
const fields = document.getElementById("setup-fields");
const status = document.getElementById("run-status");
const error = document.getElementById("error");
const runButton = document.getElementById("run");
const resetButton = document.getElementById("reset");
const baseline = document.getElementById("baseline");
const cursor = document.getElementById("cursor");
const viewButtons = [...document.querySelectorAll("[data-view]")];
const plots = ["first", "second"].map(id => new LineChart(document.getElementById(id + "-plot"), inspect));
const metricCards = [...document.querySelectorAll("#run-metrics .metric")];
const biasInput = form.elements.namedItem("brake_bias_pct");
const lapMap = document.getElementById("lap-map");
const trackMap = new TrackMap(document.getElementById("track-map"), inspect);
const sectors = document.getElementById("lap-sectors");
const pinLap = document.getElementById("pin-lap");
const clearLap = document.getElementById("clear-lap");
const deltaPlot = document.getElementById("second-plot");
const deltaEmpty = document.getElementById("lap-delta-empty");
const appliedSetupKey = "pit-wall-applied-setup-v1";
const raceDashboard = new RaceDashboard(
  document.getElementById("race-dashboard"),
  inputs => postSetup("/race", inputs),
  tweak => {
    const input = form.elements.namedItem(tweak.field);
    const group = input.closest("details");
    if (group) group.open = true;
    input.value = tweak.value;
    input.dispatchEvent(new Event("input", {bubbles: true}));
    input.focus();
  },
  inputs => postSetup("/auto-tune", inputs),
  applyTunedSetup,
);

let preset, reference, result, currentInputs, pinnedLap;
let view = "race";

function updateError(message) {
  error.textContent = message;
  error.hidden = !message;
}

async function request(path, options) {
  const response = await fetch(path, options);
  if (response.ok) return response.json();
  const data = await response.json().catch(() => ({}));
  if (Array.isArray(data.detail)) {
    const issue = data.detail[0];
    const field = issue.loc?.at(-1);
    const label = typeof field === "string" && field !== "body" ? field.replaceAll("_", " ") + ". " : "";
    throw new Error(label + issue.msg);
  }
  throw new Error(typeof data.detail === "string" ? data.detail : "The simulator could not finish the request.");
}

function postSetup(path, inputs) {
  return request(path, {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify(inputs),
  });
}

function savedSetup() {
  try {
    const saved = JSON.parse(localStorage.getItem(appliedSetupKey));
    return saved?.inputs && saved?.plan ? saved : null;
  } catch {
    return null;
  }
}

function saveSetup(data) {
  try {
    if (data) localStorage.setItem(appliedSetupKey, JSON.stringify(data));
    else localStorage.removeItem(appliedSetupKey);
  } catch {
    // Live controls still work if the browser blocks storage.
  }
}

async function applyTunedSetup(setup, plan, canApply) {
  const inputs = {...currentInputs, ...setup};
  setBusy(true);
  updateError("");
  try {
    const simulated = await postSetup("/simulate", inputs);
    if (!canApply()) throw new Error("Race options changed during the search. Run the auto tuner again.");
    fillForm(inputs);
    form.elements.namedItem("downforce_coefficient").closest("details").open = true;
    raceDashboard.acceptAppliedSetup(inputs, plan);
    saveSetup({inputs, plan});
    showResult(inputs, simulated);
    status.textContent = "Auto-tuned aero setup and pit plan applied.";
  } finally {
    setBusy(false);
  }
}

function setBusy(busy) {
  fields.disabled = busy;
  runButton.disabled = busy;
  resetButton.disabled = busy;
  form.setAttribute("aria-busy", String(busy));
}

function fillForm(inputs) {
  for (const [name, value] of Object.entries(inputs)) {
    const input = form.elements.namedItem(name);
    input.value = Array.isArray(value)
      ? value.map(item => Array.isArray(item) ? item.join(", ") : item).join(name === "gear_ratios" ? ", " : "\n")
      : value;
  }
  updateBias();
}

function updateBias() {
  const front = biasInput.valueAsNumber;
  if (!Number.isFinite(front) || front < 0 || front > 100) return;
  document.getElementById("front-bias-value").textContent = format(front, 0) + "% front";
  document.getElementById("rear-bias-value").textContent = format(100 - front, 0) + "% rear";
  document.getElementById("bias-fill").style.width = front + "%";
}

function parseList(text, label) {
  const values = text.split(",").map(value => value.trim());
  if (values.some(value => !value || !Number.isFinite(Number(value)))) {
    throw new Error(label + " must contain comma-separated numbers.");
  }
  return values.map(Number);
}

function readForm() {
  const data = Object.fromEntries(new FormData(form));
  const inputs = {};
  for (const [key, raw] of Object.entries(data)) {
    if (key === "gear_ratios") {
      inputs[key] = parseList(raw, "Gear ratios");
    } else if (key === "torque_curve_nm") {
      inputs[key] = raw.trim().split(/\r?\n/).filter(line => line.trim()).map(line => {
        const pair = parseList(line, "Torque curve");
        if (pair.length !== 2) throw new Error("Enter one RPM, Nm pair per torque curve line.");
        return pair;
      });
    } else {
      inputs[key] = Number(raw);
    }
  }
  return inputs;
}

function activeReference() {
  return view === "lap" && pinnedLap ? pinnedLap : reference;
}

function lapReferenceLabel() {
  return pinnedLap ? "Pinned setup" : "Preset";
}

function renderMetrics(comparison) {
  const metrics = views[view].metrics(result.metrics, comparison.metrics, currentInputs, preset.inputs, lapReferenceLabel());
  metricCards.forEach((node, index) => {
    const [label, value, unit, detail, digits = 1] = metrics[index];
    const numeric = typeof value === "number";
    const number = node.querySelector("strong");
    node.querySelector("dt").textContent = label;
    number.classList.toggle("word", typeof value === "string" && /^[A-Z]/i.test(value));
    number.textContent = numeric ? format(value, digits) : (value ?? "—");
    node.querySelector("dd > span").textContent = unit;
    node.querySelector(".metric-detail").textContent = detail;
  });
}

function renderSectors(comparison) {
  const current = result.metrics.lap_sector_times_s;
  const prior = comparison.metrics.lap_sector_times_s;
  pinLap.disabled = !current.length || pinnedLap === result;
  clearLap.hidden = !pinnedLap;
  [...sectors.querySelectorAll("tbody tr")].forEach((row, i) => {
    const [nowCell, baselineCell, deltaCell] = row.querySelectorAll("td");
    const delta = current[i] == null || prior[i] == null ? null : current[i] - prior[i];
    nowCell.textContent = current[i] == null ? "—" : format(current[i], 3);
    baselineCell.textContent = prior[i] == null ? "—" : format(prior[i], 3);
    deltaCell.textContent = delta == null ? "—" : lapDelta(delta);
    deltaCell.classList.toggle("delta-faster", delta != null && delta < -0.0005);
    deltaCell.classList.toggle("delta-slower", delta != null && delta > 0.0005);
  });
}

function inspect(value) {
  if (!result || view === "race") return;
  const {xKey, unit, read} = views[view];
  cursor.value = Math.max(Number(cursor.min), Math.min(Number(cursor.max), value));
  const row = nearest(result[view], xKey, Number(cursor.value));
  cursor.setAttribute("aria-valuetext", format(row[xKey], xKey === "rpm" ? 0 : 2) + " " + unit);
  for (const plot of plots) plot.setCursor(row[xKey]);
  if (view === "lap") trackMap.setCursor(result.lap.indexOf(row));
  document.getElementById("sample-readout").textContent = read(row).join(" · ");
}

function renderView() {
  const isRace = view === "race";
  for (const button of viewButtons) button.setAttribute("aria-pressed", String(button.dataset.view === view));
  raceDashboard.show(isRace);
  for (const id of ["run-metrics", "simulation-telemetry", "model-note"]) {
    document.getElementById(id).hidden = isRace;
  }
  if (isRace) return;
  const config = views[view];
  const isLap = view === "lap";
  document.getElementById("telemetry-heading").textContent = config.title;
  document.getElementById("view-description").textContent = config.description;
  document.getElementById("model-note").textContent = config.note;
  if (!result) return;
  const comparison = activeReference();
  renderMetrics(comparison);
  const rows = result[view];
  const series = baseline.checked ? [{rows: comparison[view], dashed: true}, {rows}] : [{rows}];
  const hasDelta = isLap && result.metrics.lap_time_s != null && comparison.metrics.lap_time_s != null;
  lapMap.hidden = !isLap;
  sectors.hidden = !isLap;
  deltaPlot.hidden = isLap && !hasDelta;
  deltaEmpty.hidden = !isLap || hasDelta;
  document.getElementById("telemetry-charts").classList.toggle("lap-charts", isLap);
  if (isLap) {
    document.getElementById("track-name").textContent = result.track.name;
    trackMap.update(result.track, rows);
    renderSectors(comparison);
  }
  config.plots.forEach(({title, unit, yKey, guide, guideLabel, symmetric}, index) => {
    const caption = document.getElementById((index === 0 ? "first" : "second") + "-plot-title");
    const suffix = document.createElement("span");
    suffix.textContent = unit;
    caption.replaceChildren(title, suffix);
    if (isLap && index === 1 && !hasDelta) return;
    const plotSeries = isLap && index === 1 ? [{
      rows: rows.map((row, i) => ({...row, delta: row.time - comparison.lap[i].time})),
    }] : series;
    plots[index].update(plotSeries, {
      xKey: config.xKey, xUnit: config.unit, yKey, guide, guideLabel, symmetric,
      color: index === 0 ? "--trace" : "--trace-alt",
      band: view === "extended" && index === 0 ? [180, 200] : null,
    });
  });
  cursor.min = rows[0][config.xKey];
  cursor.max = rows.at(-1)[config.xKey];
  cursor.step = "any";
  cursor.disabled = false;
  document.getElementById("cursor-label").textContent = config.cursorLabel;
  document.getElementById("baseline-label").textContent = isLap ? lapReferenceLabel() : config.baseline?.(preset.inputs) ?? "Preset";
  document.getElementById("run-specs").textContent = config.specs(currentInputs, result.track);
  inspect(Number(cursor.value));
}

function inspectDefault() {
  if (result && view !== "race") inspect(views[view].initial(currentInputs, result));
}

function showResult(inputs, data) {
  result = data;
  currentInputs = inputs;
  raceDashboard.setInputs(inputs);
  renderView();
  inspectDefault();
  status.textContent = "Showing the latest run.";
}

form.addEventListener("submit", async event => {
  event.preventDefault();
  if (!preset) return;
  updateError("");
  let inputs;
  try {
    inputs = readForm();
  } catch (problem) {
    updateError(problem.message);
    return;
  }
  setBusy(true);
  status.textContent = "Running simulations…";
  try {
    showResult(inputs, await postSetup("/simulate", inputs));
    saveSetup({inputs, plan: {...raceDashboard.racePlan(), circuit: raceDashboard.roundId}});
  } catch (problem) {
    updateError(problem.message);
    status.textContent = "The previous results are still displayed.";
  } finally {
    setBusy(false);
  }
});

form.addEventListener("input", event => {
  if (event.target === biasInput) updateBias();
  status.textContent = "Run simulations to apply your changes.";
});
form.addEventListener("invalid", event => {
  const group = event.target.closest("details");
  if (group) group.open = true;
}, true);
resetButton.addEventListener("click", () => {
  updateError("");
  fillForm(preset.inputs);
  showResult(preset.inputs, reference);
  saveSetup(null);
});
for (const button of viewButtons) {
  button.addEventListener("click", () => {
    view = button.dataset.view;
    renderView();
    inspectDefault();
  });
}
baseline.addEventListener("change", renderView);
cursor.addEventListener("input", () => inspect(Number(cursor.value)));
pinLap.addEventListener("click", () => {
  pinnedLap = result;
  renderView();
});
clearLap.addEventListener("click", () => {
  pinnedLap = null;
  renderView();
});
sectors.addEventListener("click", event => {
  const button = event.target.closest("[data-sector]");
  if (button && result) inspect(result.track.sector_boundaries_m[Number(button.dataset.sector)]);
});

try {
  preset = await request("/vehicle-preset");
  document.getElementById("vehicle-name").textContent = preset.name + " · " + preset.engine_name;
  fillForm(preset.inputs);
  reference = await postSetup("/simulate", preset.inputs);
  const saved = savedSetup();
  if (saved) {
    const inputs = Object.fromEntries(Object.entries(preset.inputs).map(([key, value]) => [key, saved.inputs[key] ?? value]));
    try {
      const restored = await postSetup("/simulate", inputs);
      fillForm(inputs);
      raceDashboard.restorePlan(saved.plan);
      showResult(inputs, restored);
    } catch {
      saveSetup(null);
      showResult(preset.inputs, reference);
    }
  } else {
    showResult(preset.inputs, reference);
  }
  setBusy(false);
} catch (problem) {
  updateError(problem.message);
  status.textContent = "Reload the dashboard to retry loading the preset.";
}
