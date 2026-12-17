const PHASE_COLORS = {
  accelerating: "--trace",
  braking: "--accent",
  cornering: "--trace-alt",
  coasting: "--compare",
};

export class TrackMap {
  constructor(canvas, selectPoint) {
    this.canvas = canvas;
    this.context = canvas.getContext("2d");
    new ResizeObserver(() => this.draw()).observe(canvas);
    if (selectPoint) canvas.addEventListener("pointerdown", event => {
      if (!this.screenPoints) return;
      const frame = canvas.getBoundingClientRect();
      const x = event.clientX - frame.left;
      const y = event.clientY - frame.top;
      let nearest = 0;
      let distance = 24;
      for (const [index, [px, py]] of this.screenPoints.entries()) {
        const separation = Math.hypot(px - x, py - y);
        if (separation < distance) {
          nearest = index;
          distance = separation;
        }
      }
      if (distance < 24) selectPoint(this.samples[nearest].distance);
    });
  }

  update(track, samples) {
    this.track = track;
    this.samples = samples;
    this.index = null;
    this.highlight = null;
    this.draw();
  }

  setCursor(index) {
    this.index = index;
    this.draw();
  }

  setField(markers) {
    this.markers = markers;
    this.draw();
  }

  setHighlight(start, end) {
    this.highlight = start == null ? null : [start, end];
    this.draw();
  }

  draw() {
    const {canvas, context: ctx} = this;
    const {width, height} = canvas.getBoundingClientRect();
    if (!this.track || !width || !height) return;
    const dpr = window.devicePixelRatio || 1;
    canvas.width = Math.round(width * dpr);
    canvas.height = Math.round(height * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

    const coords = this.track.map;
    const xValues = coords.map(([x]) => x);
    const yValues = coords.map(([, y]) => y);
    const xMin = Math.min(...xValues);
    const xMax = Math.max(...xValues);
    const yMin = Math.min(...yValues);
    const yMax = Math.max(...yValues);
    const scale = Math.min((width - 48) / (xMax - xMin), (height - 56) / (yMax - yMin));
    const xOffset = (width - (xMax - xMin) * scale) / 2;
    const yOffset = (height - (yMax - yMin) * scale) / 2;
    const points = coords.map(([x, y]) => [xOffset + (x - xMin) * scale, yOffset + (yMax - y) * scale]);
    this.screenPoints = points;

    const style = getComputedStyle(canvas);
    const color = name => style.getPropertyValue(name).trim();
    ctx.strokeStyle = color("--grid");
    ctx.lineWidth = 1;
    ctx.globalAlpha = 0.65;
    ctx.beginPath();
    for (let x = 16; x < width; x += 24) {
      ctx.moveTo(x + 0.5, 0);
      ctx.lineTo(x + 0.5, height);
    }
    for (let y = 16; y < height; y += 24) {
      ctx.moveTo(0, y + 0.5);
      ctx.lineTo(width, y + 0.5);
    }
    ctx.stroke();
    ctx.globalAlpha = 1;
    ctx.lineCap = "round";
    ctx.lineJoin = "round";

    function stroke(start, end, ink, thickness) {
      ctx.strokeStyle = ink;
      ctx.lineWidth = thickness;
      ctx.beginPath();
      ctx.moveTo(...points[start]);
      for (let i = start + 1; i <= end; i++) ctx.lineTo(...points[i]);
      ctx.stroke();
    }

    stroke(0, points.length - 1, color("--border"), 12);
    let start = 0;
    for (let i = 1; i < points.length; i++) {
      if (this.samples[i].phase !== this.samples[start].phase || i === points.length - 1) {
        stroke(start, i, color(PHASE_COLORS[this.samples[start].phase]), 6);
        start = i;
      }
    }
    if (this.highlight) {
      const [startDistance, endDistance] = this.highlight;
      const start = this.samples.findIndex(sample => sample.distance >= startDistance);
      const end = this.samples.findIndex(sample => sample.distance >= endDistance);
      if (start >= 0 && end > start) {
        ctx.globalAlpha = 0.65;
        stroke(start, end, color("--ink"), 10);
        ctx.globalAlpha = 1;
      }
    }

    ctx.lineCap = "butt";
    ctx.lineWidth = 2;
    ctx.strokeStyle = color("--ink");
    ctx.font = "600 11px system-ui, sans-serif";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillStyle = color("--ink");
    const marks = ["S/F", "S2", "S3"];
    for (const [sector, boundary] of this.track.sector_boundaries_m.slice(0, 3).entries()) {
      const mark = marks[sector];
      const i = this.samples.findIndex(sample => sample.distance >= boundary);
      if (i < 0) continue;
      const [x, y] = points[i];
      const [px, py] = points[i + 1];
      const norm = Math.hypot(px - x, py - y);
      const nx = -(py - y) / norm;
      const ny = (px - x) / norm;
      ctx.beginPath();
      ctx.moveTo(x - nx * 7, y - ny * 7);
      ctx.lineTo(x + nx * 7, y + ny * 7);
      ctx.stroke();
      ctx.fillText(mark, x + nx * 17, y + ny * 17);
    }

    if (this.index != null) {
      ctx.strokeStyle = color("--ink");
      ctx.fillStyle = color("--inset");
      ctx.beginPath();
      ctx.arc(...points[this.index], 6, 0, 2 * Math.PI);
      ctx.fill();
      ctx.stroke();
    }

    for (const marker of this.markers ?? []) {
      const end = Math.max(1, coords.findIndex(([, , fraction]) => fraction >= marker.fraction));
      const start = end - 1;
      const fraction = (marker.fraction - coords[start][2]) / (coords[end][2] - coords[start][2]);
      const [p, q] = [points[start], points[end]];
      const vx = q[0] - p[0];
      const vy = q[1] - p[1];
      const scale = marker.lane / Math.max(0.001, Math.hypot(vx, vy));
      const x = p[0] + vx * fraction - vy * scale;
      const y = p[1] + vy * fraction + vx * scale;
      ctx.strokeStyle = color("--inset");
      ctx.fillStyle = color(marker.color);
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.arc(x, y, 5.2, 0, 2 * Math.PI);
      ctx.fill();
      ctx.stroke();
    }
  }
}
