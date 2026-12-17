export function format(number, digits = 1) {
  return number.toLocaleString("en-US", {
    minimumFractionDigits: digits, maximumFractionDigits: digits,
  });
}

function change(current, preset, unit, context = "preset", digits = 2) {
  if (current == null || preset == null) return "";
  const delta = current - preset;
  if (Math.abs(delta) < 0.5 * 10 ** -digits) return "Matches " + context;
  return (delta > 0 ? "+" : "−") + format(Math.abs(delta), digits) + " " + unit + " vs. " + context;
}

export function lapTime(seconds) {
  if (seconds == null) return "—";
  const millis = Math.round(seconds * 1000);
  return Math.floor(millis / 60000) + ":" + (millis % 60000 / 1000).toFixed(3).padStart(6, "0");
}

export function lapDelta(seconds) {
  const delta = Math.round(seconds * 1000) / 1000;
  if (delta === 0) return "0.000";
  return (delta > 0 ? "+" : "−") + format(Math.abs(delta), 3);
}

const drivingReading = row => [
  format(row.time, 2) + " s", format(row.speed) + " mph", format(row.accel, 2) + " g",
  "Gear " + row.gear, format(row.rpm, 0) + " rpm",
];

const driving = {
  xKey: "time", unit: "s", cursorLabel: "Inspect time",
  plots: [
    {title: "Speed", unit: "mph", yKey: "speed"},
    {title: "Longitudinal acceleration", unit: "g", yKey: "accel"},
  ],
  read: drivingReading,
  note: "Level surface · Fixed driven-axle load · Instantaneous shifts",
  specs: input => format(input.mass_kg, 0) + " kg · " + format(input.boost_psi) + " psi",
  metrics: (m, prior) => [
    ["0–60 mph", m.zero_to_sixty_s, "s", m.zero_to_sixty_s == null ? "Unreached" : change(m.zero_to_sixty_s, prior.zero_to_sixty_s, "s"), 2],
    ["Quarter mile", m.quarter_mile_s, "s", m.quarter_mile_finish_mph == null ? "Unreached" : format(m.quarter_mile_finish_mph) + " mph at finish", 2],
    ["Peak speed · 120 s", m.top_speed_mph, "mph", format(m.redline_speed_mph) + " mph gearing ceiling"],
    ["Peak acceleration", m.peak_g, "g", change(m.peak_g, prior.peak_g, "g"), 2],
  ],
};

export const views = {
  lap: {
    title: "Lap telemetry",
    description: "Track activity, speed trace, and time gained or lost",
    xKey: "distance", unit: "m", cursorLabel: "Inspect lap distance",
    initial: (_input, run) => run.lap.find(sample => sample.phase === "braking")?.distance ?? 0,
    plots: [
      {title: "Lap speed", unit: "mph", yKey: "speed"},
      {title: "Cumulative time delta", unit: "s", yKey: "delta", guide: 0, guideLabel: "Reference", symmetric: true},
    ],
    read: row => [
      format(row.distance, 0) + " m", lapTime(row.time), format(row.speed) + " mph",
      row.phase[0].toUpperCase() + row.phase.slice(1) + (row.turn ? " · T" + row.turn : ""),
    ],
    note: "Flying lap · Fixed centerline · Level surface · Instantaneous shifts",
    specs: (input, track) => track.name + " · " + format(track.length_m / 1000, 3) + " km",
    metrics: (m, prior, _input, _original, label) => {
      const comparable = m.lap_time_s != null && prior.lap_time_s != null;
      const difference = comparable ? m.lap_time_s - prior.lap_time_s : null;
      return [
        ["Lap time", lapTime(m.lap_time_s), "", m.lap_time_s == null ? "No timed lap for this setup" : "Current setup"],
        ["Reference lap", lapTime(prior.lap_time_s), "", label],
        ["Lap delta", difference == null ? "—" : lapDelta(difference), "s",
          difference == null ? "" : Math.abs(difference) < 0.0005 ? "Matches reference" : difference < 0 ? "Faster" : "Slower"],
        ["Peak speed", m.lap_peak_mph, "mph", "On this lap"],
      ];
    },
  },
  braking: {
    title: "Braking telemetry",
    description: "Speed and distance from brake application to a stop",
    xKey: "time", unit: "s", cursorLabel: "Inspect braking time",
    initial: (_inputs, run) => run.metrics.stopping_time_s,
    plots: [
      {title: "Braking speed", unit: "mph", yKey: "speed"},
      {title: "Stopping distance", unit: "m", yKey: "distance"},
    ],
    read: row => [format(row.time, 2) + " s", format(row.speed) + " mph", format(row.distance, 2) + " m", format(-row.accel, 2) + " g decel"],
    note: "Level surface · Fixed bias · First axle to saturate limits brake force",
    specs: input => format(input.brake_entry_mph, 0) + " mph entry · " + format(input.brake_bias_pct, 0) + "% front bias",
    baseline: input => "Preset · " + format(input.brake_entry_mph, 0) + " mph entry",
    metrics: (m, prior, input, original) => {
      const context = input.brake_entry_mph === original.brake_entry_mph
        ? "preset" : format(original.brake_entry_mph, 0) + " mph preset";
      const limit = m.brake_limit.includes("tire") ? m.brake_limit.split(" ")[0] + " axle" : m.brake_limit;
      return [
        ["Stopping distance", m.stopping_distance_m, "m", change(m.stopping_distance_m, prior.stopping_distance_m, "m", context), 2],
        ["Time to stop", m.stopping_time_s, "s", change(m.stopping_time_s, prior.stopping_time_s, "s", context), 2],
        ["Peak deceleration", m.peak_braking_g, "g", change(m.peak_braking_g, prior.peak_braking_g, "g"), 2],
        ["Brake limit", limit, "", format(input.brake_bias_pct, 0) + "% front bias"],
      ];
    },
  },
  cornering: {
    title: "Cornering telemetry",
    description: "Sustainable speed and lateral grip demand across corner radii",
    xKey: "radius", unit: "m", cursorLabel: "Inspect corner radius",
    initial: input => input.corner_radius_m,
    plots: [
      {title: "Maximum corner speed", unit: "mph", yKey: "speed"},
      {title: "Grip demand at 60 mph", unit: "%", yKey: "grip_use", guide: 100, guideLabel: "Grip limit"},
    ],
    read: row => [format(row.radius, 1) + " m radius", format(row.speed) + " mph max", format(row.grip_use, 0) + "% grip at 60 mph"],
    note: "Steady-state skidpad · Tire load transfer · Speed-dependent aero",
    specs: input => format(input.mass_kg, 0) + " kg · μ " + format(input.grip, 2),
    metrics: (m, prior, input, original) => {
      const sameRadiusPresetSpeed = prior.corner_speed_mph * Math.sqrt(input.corner_radius_m / original.corner_radius_m);
      return [
        ["Corner speed", m.corner_speed_mph, "mph", change(m.corner_speed_mph, sameRadiusPresetSpeed, "mph", "preset", 1)],
        ["Lateral grip", m.lateral_g, "g", change(m.lateral_g, prior.lateral_g, "g"), 2],
        ["Corner radius", input.corner_radius_m, "m", "Selected turn"],
        ["Grip at 60 mph", m.corner_grip_use_pct, "%", "100% is the modeled limit", 0],
      ];
    },
  },
  quarter: {
    ...driving,
    title: "Quarter-mile telemetry",
    description: "From launch to the quarter-mile marker",
    initial: () => 4,
  },
  extended: {
    ...driving,
    title: "Top-speed telemetry",
    description: "Full throttle over 120 seconds",
    initial: () => 80,
  },
  engine: {
    title: "Engine telemetry",
    description: "Torque and power across the usable RPM range",
    xKey: "rpm", unit: "rpm", cursorLabel: "Inspect engine speed",
    initial: () => 4000,
    plots: [
      {title: "Engine torque", unit: "Nm", yKey: "torque"},
      {title: "Engine power", unit: "kW", yKey: "power"},
    ],
    read: row => [format(row.rpm, 0) + " rpm", format(row.torque) + " Nm", format(row.power) + " kW"],
    note: "Steady-state engine curve · Boost scales torque · Knock severity is a model index",
    specs: input => format(input.boost_psi) + " psi · AFR " + format(input.afr),
    metrics: (m, prior, input) => [
      ["Peak torque", m.peak_torque_nm, "Nm", change(m.peak_torque_nm, prior.peak_torque_nm, "Nm", "preset", 1)],
      ["Peak power", m.peak_power_kw, "kW", change(m.peak_power_kw, prior.peak_power_kw, "kW", "preset", 1)],
      ["Knock severity", 100 * m.knock_severity, "%", "Model index", 0],
      ["Redline", input.redline_rpm, "rpm", "", 0],
    ],
  },
};
