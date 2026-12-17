const PADDING = {left: 46, right: 16, top: 14, bottom: 34};
const format = new Intl.NumberFormat("en-US", {maximumFractionDigits: 2});

function niceStep(span, count) {
  const step = span / count;
  const scale = 10 ** Math.floor(Math.log10(step));
  return ([1, 2, 2.5, 5, 10].find(unit => unit * scale >= step) ?? 10) * scale;
}

export function nearest(rows, key, value) {
  return rows.reduce((best, row) =>
    Math.abs(row[key] - value) < Math.abs(best[key] - value) ? row : best
  );
}

export class LineChart {
  constructor(canvas, selectPoint) {
    this.canvas = canvas;
    this.context = canvas.getContext("2d");
    this.selectPoint = selectPoint;
    new ResizeObserver(() => this.draw()).observe(canvas);
    canvas.addEventListener("pointerdown", event => this.pointAt(event));
    canvas.addEventListener("pointermove", event => {
      if (event.pointerType === "mouse") this.pointAt(event);
    });
  }

  pointAt(event) {
    if (!this.series) return;
    const box = this.canvas.getBoundingClientRect();
    const ratio = (event.clientX - box.left - PADDING.left) / (box.width - PADDING.left - PADDING.right);
    if (ratio < 0 || ratio > 1) return;
    this.selectPoint(this.domain[0] + ratio * (this.domain[1] - this.domain[0]));
  }

  update(series, options) {
    this.series = series;
    this.options = options;
    this.draw();
  }

  setCursor(value) {
    this.cursor = value;
    this.draw();
  }

  draw() {
    const {canvas, context: ctx} = this;
    const {width, height} = canvas.getBoundingClientRect();
    if (!this.series || !width || !height) return;
    const ratio = window.devicePixelRatio || 1;
    canvas.width = Math.round(width * ratio);
    canvas.height = Math.round(height * ratio);
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);

    const {xKey, yKey, xUnit, band, guide, guideLabel, symmetric} = this.options;
    const rows = this.series.flatMap(series => series.rows);
    const xMin = Math.min(...rows.map(row => row[xKey]));
    const xMax = Math.max(xMin + 1, ...rows.map(row => row[xKey]));
    this.domain = [xMin, xMax];
    const values = rows.map(row => row[yKey]);
    const spread = symmetric ? Math.max(0.1, ...values.map(Math.abs)) : 0;
    const yMin = symmetric ? -spread : Math.min(0, ...values);
    const yMax = symmetric ? spread : Math.max(0.1, band?.[1] ?? 0, guide ?? 0, ...values);
    const yStep = niceStep(yMax - yMin, 5);
    const low = Math.floor(yMin / yStep) * yStep;
    const high = Math.ceil(yMax / yStep) * yStep;
    const right = width - PADDING.right;
    const bottom = height - PADDING.bottom;
    const x = value => PADDING.left + (value - xMin) / (xMax - xMin) * (right - PADDING.left);
    const y = value => bottom - (value - low) / (high - low) * (bottom - PADDING.top);
    const style = getComputedStyle(canvas);
    const color = name => style.getPropertyValue(name).trim();
    const traceColor = color(this.options.color);

    if (band) {
      ctx.globalAlpha = 0.10;
      ctx.fillStyle = traceColor;
      ctx.fillRect(PADDING.left, y(band[1]), right - PADDING.left, y(band[0]) - y(band[1]));
      ctx.globalAlpha = 1;
    }

    ctx.font = "11px system-ui, sans-serif";
    ctx.fillStyle = color("--muted");
    ctx.textBaseline = "middle";
    ctx.textAlign = "right";
    ctx.strokeStyle = color("--grid");
    ctx.lineWidth = 1;
    for (let value = low; value <= high + yStep / 10; value += yStep) {
      const at = y(value);
      ctx.beginPath();
      ctx.moveTo(PADDING.left, at);
      ctx.lineTo(right, at);
      ctx.stroke();
      ctx.fillText(format.format(Math.abs(value) < 1e-10 ? 0 : value), PADDING.left - 8, at);
    }
    const xStep = niceStep(xMax - xMin, width > 420 ? 6 : 4);
    ctx.textAlign = "center";
    for (let value = Math.ceil(xMin / xStep) * xStep; value <= xMax; value += xStep) {
      const at = x(value);
      ctx.beginPath();
      ctx.moveTo(at, bottom);
      ctx.lineTo(at, bottom + 4);
      ctx.stroke();
      ctx.fillText(format.format(value), Math.min(right - 6, at), bottom + 13);
    }
    ctx.textAlign = "right";
    ctx.fillText(xUnit, right, height - 7);

    if (guide != null) {
      ctx.strokeStyle = color("--compare");
      ctx.setLineDash([3, 4]);
      ctx.beginPath();
      ctx.moveTo(PADDING.left, y(guide));
      ctx.lineTo(right, y(guide));
      ctx.stroke();
      ctx.setLineDash([]);
      ctx.fillText(guideLabel, right - 3, y(guide) - 8);
    }

    for (const series of this.series) {
      ctx.strokeStyle = series.dashed ? color("--compare") : traceColor;
      ctx.lineWidth = series.dashed ? 1.5 : 2.4;
      ctx.setLineDash(series.dashed ? [5, 5] : []);
      ctx.lineJoin = "round";
      ctx.beginPath();
      series.rows.forEach((row, i) => {
        const action = i === 0 ? "moveTo" : "lineTo";
        ctx[action](x(row[xKey]), y(row[yKey]));
      });
      ctx.stroke();
    }
    ctx.setLineDash([]);

    if (this.cursor != null) {
      const at = x(this.cursor);
      const current = nearest(this.series.at(-1).rows, xKey, this.cursor);
      ctx.strokeStyle = color("--compare");
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(at, PADDING.top);
      ctx.lineTo(at, bottom);
      ctx.stroke();
      ctx.fillStyle = traceColor;
      ctx.beginPath();
      ctx.arc(x(current[xKey]), y(current[yKey]), 3.5, 0, 2 * Math.PI);
      ctx.fill();
    }
  }
}
