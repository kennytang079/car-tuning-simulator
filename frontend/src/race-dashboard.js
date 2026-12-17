import { TrackMap } from "./track-map.js";
import { format, lapTime } from "./telemetry-views.js";
import { DRIVER_COLORS, replayAt } from "./race-timing.js";
import { renderRaceAnalysis, zoneRange } from "./race-analysis.js";
import { AutoTuner } from "./auto-tuner.js";

export class RaceDashboard {
  constructor(root, load, applyTweak, tune, loadSetup) {
    this.root = root;
    this.load = load;
    this.applyTweak = applyTweak;
    for (const [key, id] of Object.entries({
      results: "race-results", status: "race-status", trackName: "race-track-name",
      roundButtons: "race-rounds", lapsSelect: "race-laps", strategy: "race-strategy", pitLap: "race-pit-lap",
      standings: "race-standings", comparison: "race-comparison", sources: "race-sources",
      clock: "race-clock", readout: "race-clock-readout", play: "race-play", ourState: "race-our-state",
      eventList: "race-events-list", eventLabel: "race-events-label", benchmark: "race-benchmark",
    })) this[key] = root.querySelector("#" + id);
    this.map = new TrackMap(root.querySelector("#race-track"));
    this.roundId = "silverstone";
    this.requestNumber = 0;
    this.autoTuner = new AutoTuner(root.querySelector("#auto-tune-panel"), {
      request: tune,
      inputs: () => this.raceInputs(),
      showReplay: (laps, rounds, type) => this.showRaceResults(laps, rounds, type),
      apply: async summary => {
        const revision = this.requestNumber;
        await loadSetup(summary.setup, {
          race_laps: Number(this.lapsSelect.value),
          pit_strategy: summary.strategy.stop ? "one-stop" : "no-stop",
          pit_lap: summary.strategy.pit_lap,
          circuit: summary.id,
        }, () => revision === this.requestNumber);
      },
    });
    this.syncPitOptions();
    for (const select of [this.lapsSelect, this.strategy, this.pitLap]) {
      select.addEventListener("change", () => {
        this.syncPitOptions();
        this.refresh();
      });
    }
    this.clock.addEventListener("input", () => {
      this.pause();
      this.seek(this.clock.valueAsNumber);
    });
    this.benchmark.addEventListener("change", () => {
      this.map.setHighlight(null, null);
      renderRaceAnalysis(this.root, this.round, this.benchmark.value);
    });
    this.play.addEventListener("click", () => {
      if (this.frame != null) this.pause();
      else this.start();
    });
    root.addEventListener("click", event => {
      const button = event.target.closest("button");
      if (!button) return;
      if (button.dataset.round) {
        this.roundId = button.dataset.round;
        this.renderRound();
      } else if (button.dataset.lossZone != null) {
        for (const zone of this.root.querySelectorAll("[data-loss-zone]")) {
          zone.setAttribute("aria-pressed", String(zone === button));
        }
        const driver = this.benchmark.value || this.round.analysis.reference;
        this.inspectZone(this.round.analysis.comparisons[driver].zones[Number(button.dataset.lossZone)]);
      } else if (button.dataset.tweak != null) {
        this.applyTweak(this.round.analysis.tweaks[Number(button.dataset.tweak)]);
      } else if (button.dataset.raceTime != null) {
        this.pause();
        this.seek(Number(button.dataset.raceTime));
      }
    });
  }

  setInputs(inputs) {
    this.inputs = inputs;
    if (!this.root.hidden) this.refresh();
  }

  show(active) {
    this.root.hidden = !active;
    if (active) this.refresh();
    else this.pause();
  }

  syncPitOptions(pitLap = this.pitLap.value) {
    const laps = Number(this.lapsSelect.value);
    const options = [new Option("Midrace", ""), ...Array.from({length: laps - 1}, (_, i) => new Option(i + 1, i + 1))];
    this.pitLap.replaceChildren(...options);
    this.pitLap.value = pitLap != null && Number(pitLap) > 0 && Number(pitLap) < laps ? pitLap : "";
    this.pitLap.disabled = laps < 2 || this.strategy.value === "no-stop";
  }

  raceInputs() {
    return {...this.inputs, ...this.racePlan()};
  }

  racePlan() {
    return {
      race_laps: Number(this.lapsSelect.value),
      pit_strategy: this.strategy.value,
      pit_lap: this.pitLap.disabled || !this.pitLap.value ? null : Number(this.pitLap.value),
    };
  }

  restorePlan(plan) {
    if (Array.from(this.lapsSelect.options).some(option => Number(option.value) === plan.race_laps)) {
      this.lapsSelect.value = plan.race_laps;
    }
    this.strategy.value = plan.pit_strategy === "no-stop" ? "no-stop" : "one-stop";
    this.syncPitOptions(plan.pit_lap);
    this.roundId = plan.circuit ?? this.roundId;
  }

  acceptAppliedSetup(inputs, plan) {
    this.restorePlan(plan);
    this.inputs = this.requested = inputs;
    this.requestedConfig = [this.lapsSelect.value, this.strategy.value, this.pitLap.value].join("|");
    this.requestNumber++;
  }

  async refresh() {
    const config = [this.lapsSelect.value, this.strategy.value, this.pitLap.value].join("|");
    if (!this.inputs || this.requested === this.inputs && this.requestedConfig === config) return;
    this.requested = this.inputs;
    this.requestedConfig = config;
    const request = ++this.requestNumber;
    this.autoTuner.reset();
    this.pause();
    this.status.textContent = "Simulating starts, traffic, and pit strategy on four circuits…";
    try {
      const response = await this.load(this.raceInputs());
      if (request !== this.requestNumber) return;
      this.showRaceResults(response.laps, response.rounds);
    } catch (issue) {
      if (request !== this.requestNumber) return;
      this.requested = null;
      this.status.textContent = (this.rounds ? "Showing the previous race results. " : "") + issue.message;
    }
  }

  showRaceResults(laps, rounds, type) {
    this.rounds = rounds;
    this.totalLaps = laps;
    this.results.hidden = false;
    this.status.textContent = type === "tuned" ? "Auto-tuned setup and pit plan for each circuit" :
      type === "starting" ? "Starting setups and pit plans before tuning" :
      "Our setup against three 2025 qualifying benchmarks";
    this.renderComparison();
    this.renderRound();
  }

  renderRound() {
    this.pause();
    const round = this.rounds.find(item => item.id === this.roundId) ?? this.rounds[0];
    this.round = round;
    const entrants = round.race.entrants;
    const entries = new Map(round.entries.map(entry => [entry.code, entry]));
    this.field = entrants.map(entry => ({...entries.get(entry.code), ...entry}));
    for (const entry of round.entries) {
      if (!entrants.some(entrant => entrant.code === entry.code)) this.field.push({...entry, replay: []});
    }
    this.closeTime = round.race.end_s;
    this.clock.max = this.closeTime;
    this.trackName.textContent = round.name + " · " + format(round.length_m / 1000, 3) + " km";
    this.map.update({map: round.map, sector_boundaries_m: [0]},
      round.map.map(([, , distance], i) => ({distance, phase: round.phases[i]})));
    this.renderRoundButtons();
    this.renderStandings();
    this.renderSources();
    renderRaceAnalysis(this.root, round, this.benchmark.value);
    this.autoTuner.select(round.id);
    this.lastEventGroup = null;
    this.seek(0);
  }

  renderRoundButtons() {
    if (!this.roundButtons.children.length) {
      this.roundButtons.replaceChildren(...this.rounds.map(round => {
        const button = document.createElement("button");
        button.type = "button";
        button.dataset.round = round.id;
        button.textContent = round.name;
        return button;
      }));
    }
    for (const button of this.roundButtons.children) {
      button.setAttribute("aria-pressed", String(button.dataset.round === this.round.id));
    }
  }

  renderStandings() {
    const winner = this.field[0];
    this.standings.replaceChildren(...this.field.map((entry, index) => {
      const row = document.createElement("tr");
      const driver = document.createElement("th");
      driver.scope = "row";
      const badge = document.createElement("span");
      badge.className = "race-driver";
      badge.style.setProperty("--driver", `var(${DRIVER_COLORS[entry.code]})`);
      badge.textContent = (entry.finish == null ? "—" : index + 1) + " " + entry.name;
      const source = document.createElement("small");
      source.textContent = (entry.grid ? "Grid " + entry.grid + " · " : "") + entry.source;
      driver.append(badge, source);
      const stops = document.createElement("td");
      stops.textContent = entry.stops ?? "—";
      const gap = document.createElement("td");
      const down = this.totalLaps - entry.laps;
      gap.textContent = entry.finish == null ? "No finish" : down > 0 ? `+${down} lap${down === 1 ? "" : "s"}` :
        index === 0 ? lapTime(entry.finish) : "+" + format(entry.finish - winner.finish, 3) + " s";
      row.append(driver, stops, gap);
      return row;
    }));
  }

  renderComparison() {
    this.comparison.replaceChildren(...this.rounds.map(round => {
      const row = document.createElement("tr");
      const heading = document.createElement("th");
      heading.scope = "row";
      const button = document.createElement("button");
      button.type = "button";
      button.className = "text-button";
      button.dataset.round = round.id;
      button.textContent = round.name;
      heading.append(button);
      row.append(heading);
      for (const code of ["YOU", "ANT", "VER", "HAM"]) {
        const cell = document.createElement("td");
        cell.textContent = lapTime(round.entries.find(entry => entry.code === code).lap_time_s);
        row.append(cell);
      }
      const biggest = document.createElement("td");
      const zone = round.analysis.zones[0];
      biggest.textContent = zone ? zoneRange(zone) + " +" + format(zone.loss_s, 2) + " s" : "—";
      row.append(biggest);
      return row;
    }));
  }

  renderSources() {
    const {sources} = this.round;
    if (!sources.qualifying) {
      this.sources.textContent = "Switchback GP is fictional. Rival laps are modeled from the real-circuit benchmarks.";
      return;
    }
    const links = Object.entries({
      "Official 2025 qualifying": sources.qualifying,
      "OpenF1 lap records": sources.telemetry,
      "Circuit centerline": sources.circuit,
    }).map(([label, href]) => {
      const link = document.createElement("a");
      link.href = href;
      link.textContent = label;
      link.target = "_blank";
      link.rel = "noreferrer";
      return link;
    });
    this.sources.replaceChildren(links[0], " · ", links[1], " · ", links[2]);
  }

  renderEvents(time) {
    const events = this.round.race.events;
    const reached = events.filter(event => event.time <= time);
    const key = reached.length;
    if (this.lastEventGroup === key) return;
    this.lastEventGroup = key;
    const visible = key ? reached.slice(-5).reverse() : events.slice(0, 5);
    this.eventLabel.textContent = key ? "Latest events" : "Next events";
    this.eventList.replaceChildren(...visible.map(event => {
      const item = document.createElement("li");
      const button = document.createElement("button");
      button.type = "button";
      button.className = "text-button";
      button.dataset.raceTime = event.time;
      button.textContent = lapTime(event.time) + " · " + event.code + " " + event.text;
      item.append(button);
      return item;
    }));
    if (!visible.length) this.eventLabel.textContent = "No race events for this run.";
  }

  inspectZone(zone) {
    const start = zone.start_m / this.round.length_m;
    const end = zone.end_m / this.round.length_m;
    const middle = (start + end) / 2;
    const own = this.field.find(entry => entry.code === "YOU");
    const sample = own.replay.find(frame => frame[1] >= middle);
    this.pause();
    this.map.setHighlight(start, end);
    if (sample) this.seek(sample[0]);
  }

  seek(elapsed) {
    const time = Math.max(0, Math.min(this.closeTime, elapsed));
    this.clock.value = time;
    this.elapsed = time;
    const states = this.field.map(entry => replayAt(entry, time));
    const leaderProgress = Math.max(0, ...states.filter(Boolean).map(state => state.progress));
    const flag = this.round.race.flag_s;
    const caption = flag != null && time >= flag ? "Checkered flag" :
      time < 0.2 ? "Grid" : `Lap ${Math.min(this.totalLaps, Math.floor(leaderProgress) + 1)} of ${this.totalLaps}`;
    this.readout.textContent = lapTime(time) + " · " + caption;
    const markers = states.flatMap((state, i) => state ? [{
      fraction: state.fraction,
      color: DRIVER_COLORS[this.field[i].code],
      lane: (i - 1.5) * 5 + (state.state === "Pit lane" || state.state === "Service" ? 11 : 0),
    }] : []);
    this.map.setField(markers);
    const own = states[this.field.findIndex(entry => entry.code === "YOU")];
    this.ourState.textContent = own ? `Our car · ${format(own.speed, 0)} mph · ${own.compound} · ${format(own.grip, 0)}% tire grip · ${own.state}` :
      "Our setup has no timed lap.";
    this.renderEvents(time);
  }

  start() {
    if (this.elapsed >= this.closeTime) this.seek(0);
    const start = performance.now() - this.elapsed * 1000 / 8;
    this.play.textContent = "Pause";
    const animate = now => {
      this.seek((now - start) * 8 / 1000);
      if (this.elapsed < this.closeTime) this.frame = requestAnimationFrame(animate);
      else this.pause();
    };
    this.frame = requestAnimationFrame(animate);
  }

  pause() {
    if (this.frame != null) cancelAnimationFrame(this.frame);
    this.frame = null;
    this.play.textContent = "Play ×8";
  }
}
