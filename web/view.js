/**
 * @template {Element} T
 * @param {string} id
 * @param {{new(): T}} constructor
 */
function find(id, constructor) {
  const node = document.getElementById(id);
  if (!(node instanceof constructor)) throw new Error(`Missing element ${id}`);
  return node;
}

const dt = find("dt", HTMLInputElement);
const warp = find("warp", HTMLInputElement);
const bodies = find("count", HTMLInputElement);
const method = find("method", HTMLSelectElement);
const staticForce = find("static-force", HTMLInputElement);
const canvas = find("plot", HTMLCanvasElement);
const zoom = find("zoom", HTMLInputElement);
const showTrails = find("trails", HTMLInputElement);
const iteration = find("step-number", HTMLElement);
const time = find("time", HTMLElement);
const count = find("body-count", HTMLElement);
let presetName = "";
/** @type {import("./protocol").Reference | null} */
let active = null;
/** @type {number[][][]} */
let trails = [];
let previousStep = -1;
let bounds = 1;

/** @param {import("./protocol").PresetMetadata[]} catalog */
export function loadPresets(catalog) {
  const [item] = catalog;
  if (!item) throw new Error("No initial conditions.");
  presetName = item.name;
  dt.value = String(item.dt);
  warp.value = String(item.warp);
  bodies.value = String(item.count);
  staticForce.value = String(item.static_force);
  zoom.value = "0";
}

export function stepsPerFrame() {
  return warp.valueAsNumber;
}

export function getTiming() {
  return { dt: dt.valueAsNumber, static_force: staticForce.valueAsNumber };
}

export function getParameters() {
  return { preset: presetName, ...getTiming(), count: bodies.valueAsNumber, method: method.value };
}

/** @param {number[][]} points */
function extent(points) {
  return points.reduce((max, point) => Math.max(max, Math.hypot(...point)), 0);
}

/** @param {import("./protocol").Frame} frame @param {import("./protocol").Reference | null} reference */
export function render(frame, reference) {
  if (!reference) return;
  const [step, times, positions] = frame;
  const [radii, colors] = reference;
  iteration.textContent = step.toLocaleString();
  time.textContent = times === 0 ? "0" : times.toPrecision(5);
  count.textContent = String(positions.length);

  if (active !== reference) {
    active = reference;
    bounds = Math.max(0.02, extent(positions)) * 1.12;
    trails = positions.map(() => []);
    previousStep = -1;
  }
  const fit = extent(positions);
  if (fit > bounds && fit < 4 * bounds) bounds = fit * 1.12;
  if (!showTrails.checked) {
    trails = positions.map(() => []);
  } else if (step !== previousStep) {
    positions.forEach((position, i) => {
      trails[i].push(position);
      if (trails[i].length > 220) trails[i].shift();
    });
  }
  previousStep = step;

  const painter = canvas.getContext("2d");
  if (!painter) throw new Error("Canvas is unavailable.");
  const w = canvas.width;
  const h = canvas.height;
  const scale = Math.min(w, h) / (2 * bounds) * (2 ** zoom.valueAsNumber);

  painter.fillStyle = "#f5f8fb";
  painter.fillRect(0, 0, w, h);
  painter.strokeStyle = "#e0e8ef";
  painter.lineWidth = 1;
  painter.beginPath();
  painter.moveTo(w / 2, 0);
  painter.lineTo(w / 2, h);
  painter.moveTo(0, h / 2);
  painter.lineTo(w, h / 2);
  painter.stroke();

  if (showTrails.checked) {
    painter.strokeStyle = "#517693";
    painter.lineWidth = 1.4;
    for (const trail of trails) {
      painter.beginPath();
      trail.forEach((point, i) => {
        const [x, y] = point;
        if (i === 0) painter.moveTo(w / 2 + scale * x, h / 2 - scale * y);
        else painter.lineTo(w / 2 + scale * x, h / 2 - scale * y);
      });
      painter.stroke();
    }
  }

  positions.forEach(([x, y], index) => {
    const size = Math.min(38, Math.max(4.5, radii[index] * scale));
    painter.beginPath();
    painter.arc(w / 2 + scale * x, h / 2 - scale * y, size, 0, 2 * Math.PI);
    painter.fillStyle = `#${colors[index].toString(16).padStart(6, "0")}`;
    painter.fill();
    painter.strokeStyle = "#334f68";
    painter.lineWidth = 1.3;
    painter.stroke();
  });
}
