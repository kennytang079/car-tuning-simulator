import { format } from "./telemetry-views.js";

export function zoneRange(zone) {
  return format(zone.start_m / 1000, 2) + "–" + format(zone.end_m / 1000, 2) + " km";
}

function listItem(text) {
  const item = document.createElement("li");
  item.textContent = text;
  return item;
}

export function renderRaceAnalysis(root, round, driver) {
  const {analysis} = round;
  const code = driver || analysis.reference;
  const comparison = analysis.comparisons[code];
  const reference = root.querySelector("#race-loss-reference");
  const zones = root.querySelector("#race-loss-zones");
  const tweaks = root.querySelector("#race-tweaks");
  const referenceDriver = round.entries.find(entry => entry.code === code);
  if (comparison.gap_s == null) {
    reference.textContent = "A timed lap is needed to compare this setup.";
    zones.replaceChildren();
    tweaks.replaceChildren();
    return;
  }
  const signal = referenceDriver.source === "Pace estimate" ? "estimated" : "recorded Q3";
  const gap = comparison.gap_s >= 0 ? "+" : "−";
  reference.textContent = gap + format(Math.abs(comparison.gap_s), 2) + " s per lap vs. "
    + referenceDriver.name + " · " + signal;
  zones.replaceChildren(...comparison.zones.map((zone, i) => {
    const item = document.createElement("li");
    const button = document.createElement("button");
    button.type = "button";
    button.className = "text-button loss-zone";
    button.dataset.lossZone = i;
    button.setAttribute("aria-pressed", "false");
    const summary = document.createElement("span");
    summary.textContent = zoneRange(zone);
    const phase = document.createElement("small");
    phase.textContent = zone.phase[0].toUpperCase() + zone.phase.slice(1);
    summary.append(phase);
    const loss = document.createElement("strong");
    loss.textContent = "+" + format(zone.loss_s, 2) + " s";
    button.append(summary, loss);
    item.append(button);
    return item;
  }));
  if (!comparison.zones.length) zones.replaceChildren(listItem("No slower zones on this comparison."));
  tweaks.replaceChildren(...analysis.tweaks.slice(0, 4).map((tweak, i) => {
    const item = document.createElement("li");
    const value = document.createElement("span");
    const gain = document.createElement("small");
    gain.textContent = "−" + format(tweak.gain_s, 2) + " s/lap";
    if (tweak.knock_delta_pct > 0) gain.textContent += " · +" + tweak.knock_delta_pct + " pp knock index";
    value.textContent = tweak.label + " " + tweak.value + (tweak.unit === "%" ? "%" : " " + tweak.unit);
    value.append(gain);
    const apply = document.createElement("button");
    apply.type = "button";
    apply.className = "text-button";
    apply.dataset.tweak = i;
    apply.setAttribute("aria-label", "Apply " + tweak.label.toLowerCase() + " " + tweak.value);
    apply.textContent = "Apply";
    item.append(value, apply);
    return item;
  }));
  if (!analysis.tweaks.length) tweaks.replaceChildren(listItem("None of the tested single changes improved this lap."));
}
