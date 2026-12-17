import { format } from "./telemetry-views.js";

const MODIFICATIONS = {
  mass_kg: ["Weight", "kg", "Less mass to accelerate and brake"],
  grip: ["Tire grip", "", "More grip through corners and braking zones"],
  boost_psi: ["Boost", "psi", "More torque on corner exits and straights"],
  brake_bias_pct: ["Front brake bias", "%", "Changes how much braking each axle contributes"],
  final_drive: ["Final drive", "×", "Changes wheel torque and the gearing-limited top speed"],
  drag_coefficient: ["Base drag", "Cd", "Changes body drag before the downforce penalty"],
  downforce_coefficient: ["Downforce", "|Cʟ|", "Adds tire load and drag as speed rises"],
};
const setupValue = new Intl.NumberFormat("en-US", {maximumFractionDigits: 3});

export class AutoTuner {
  constructor(root, {request, inputs, showReplay, apply}) {
    this.root = root;
    this.request = request;
    this.inputs = inputs;
    this.showReplay = showReplay;
    this.apply = apply;
    const find = id => root.querySelector("#" + id);
    this.runButton = find("run-auto-tune");
    this.status = find("auto-tune-status");
    this.results = find("auto-tune-results");
    this.rows = find("auto-tune-rows");
    this.detailTitle = find("auto-tune-circuit");
    this.strategy = find("auto-tune-strategy");
    this.aero = find("auto-tune-aero");
    this.changes = find("auto-tune-changes");
    this.note = find("auto-tune-note");
    this.limitFields = {
      min_mass_kg: find("auto-min-mass"),
      max_grip: find("auto-max-grip"),
      max_boost_psi: find("auto-max-boost"),
      max_downforce: find("auto-max-downforce"),
    };
    this.version = 0;
    this.runButton.addEventListener("click", () => this.run());
    root.addEventListener("click", event => {
      const button = event.target.closest("[data-auto-replay]");
      if (button && this.data) this.chooseReplay(button.dataset.autoReplay);
    });
    this.loadButton = find("load-auto-setup");
    this.loadButton.addEventListener("click", async () => {
      if (!this.selected) return;
      const selected = this.selected;
      this.loadButton.disabled = true;
      try {
        await this.apply(selected);
        this.status.textContent = selected.name + " setup and pit plan applied.";
      } catch (issue) {
        this.status.textContent = issue.message;
      } finally {
        this.loadButton.disabled = false;
      }
    });
  }

  reset() {
    if (!this.data && !this.runButton.disabled) return;
    this.version++;
    this.data = null;
    this.selected = null;
    this.results.hidden = true;
    this.runButton.disabled = false;
    this.status.textContent = "Setup or race options changed. Run the search again to compare them.";
  }

  async run() {
    const limits = {};
    for (const [field, input] of Object.entries(this.limitFields)) {
      if (!input.reportValidity()) return;
      limits[field] = input.valueAsNumber;
    }
    const version = ++this.version;
    this.runButton.disabled = true;
    this.status.textContent = "Testing setups and pit windows on all four circuits…";
    try {
      const result = await this.request({...this.inputs(), ...limits});
      if (version !== this.version) return;
      this.data = result;
      this.renderRows();
      this.results.hidden = false;
      const wins = result.summary.filter(round => round.tuned.position === 1).length;
      const trials = result.summary.reduce((count, round) => count + round.race_trials, 0);
      const completed = trials + " race trials completed · " + wins + " wins out of four";
      const closest = result.summary.find(round => round.id === result.apply_round_id);
      if (closest) {
        await this.apply(closest);
        if (version !== this.version) return;
      }
      this.status.textContent = completed + (closest ? " · " + closest.name + " setup applied" : "");
      this.chooseReplay("tuned");
    } catch (issue) {
      if (version === this.version) this.status.textContent = issue.message;
    } finally {
      if (version === this.version) this.runButton.disabled = false;
    }
  }

  chooseReplay(type) {
    for (const button of this.root.querySelectorAll("[data-auto-replay]")) {
      button.setAttribute("aria-pressed", String(button.dataset.autoReplay === type));
    }
    this.showReplay(this.data.laps, type === "starting" ? this.data.starting_rounds : this.data.rounds, type);
  }

  renderRows() {
    this.rows.replaceChildren(...this.data.summary.map(round => {
      const row = document.createElement("tr");
      const name = document.createElement("th");
      name.scope = "row";
      const button = document.createElement("button");
      button.type = "button";
      button.className = "text-button";
      button.dataset.round = round.id;
      button.textContent = round.name;
      name.append(button);
      row.append(name);
      const gain = round.baseline_lap_s != null && round.tuned_lap_s != null
        ? format(round.baseline_lap_s - round.tuned_lap_s, 2) + " s" : "—";
      const gap = round.tuned_lap_s == null ? "—"
        : [(round.baseline_lap_s == null ? "—" : format(round.baseline_lap_s - round.benchmark_lap_s, 2)),
           format(round.tuned_lap_s - round.benchmark_lap_s, 2) + " s"].join(" → ");
      const flag = [round.baseline.reference_gap_laps, round.tuned.reference_gap_laps]
        .map(value => value == null ? "—" : format(value, 2)).join(" → ");
      for (const content of [setupValue.format(round.aero.downforce_coefficient), gain, gap, flag]) {
        const value = document.createElement("td");
        value.textContent = content;
        row.append(value);
      }
      return row;
    }));
  }

  select(slug) {
    if (!this.data) return;
    const selected = this.data.summary.find(round => round.id === slug);
    if (!selected) return;
    this.selected = selected;
    this.detailTitle.textContent = selected.name + " · Recommended setup";
    const strategy = selected.strategy.stop ? "One stop on lap " + selected.strategy.pit_lap : "Stay out";
    const finish = selected.tuned.position == null ? "No classified finish" : "P" + selected.tuned.position;
    this.strategy.textContent = strategy + " · " + finish + " · " + selected.lap_trials + " setups tested";
    this.aero.textContent = "At 120 mph: " + format(selected.aero.downforce_at_120_mph_n, 0)
      + " N downforce · +" + format(selected.aero.drag_penalty_at_120_mph_n, 0)
      + " N aero drag penalty · total Cd " + format(selected.aero.effective_cd, 3);
    this.changes.replaceChildren(...selected.changes.map(change => {
      const [label, unit, effect] = MODIFICATIONS[change.field];
      const item = document.createElement("li");
      const title = document.createElement("strong");
      title.textContent = label + " " + setupValue.format(change.before) + " → " + setupValue.format(change.after) + (unit ? " " + unit : "");
      const detail = document.createElement("span");
      detail.textContent = effect + (change.gain_s > 0.005 ? " · " + format(change.gain_s, 2) + " s/lap in this setup" : "");
      item.append(title, detail);
      return item;
    }));
    this.note.textContent = "Reference: " + selected.benchmark_driver + (selected.benchmark_estimated ? " (estimated pace)." : " (recorded Q3).")
      + (selected.reference_clock_s == null ? "" : " Race distance compared at " + format(selected.reference_clock_s, 1) + " s in both runs.")
      + " Simulated knock index " + format(selected.baseline_knock * 100, 0) + "% → " + format(selected.tuned_knock * 100, 0)
      + "%. Individual gains overlap.";
  }
}
