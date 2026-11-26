const canvas = document.getElementById("world-canvas");
const ctx = canvas.getContext("2d");
const layerSelect = document.getElementById("layer-select");
const aiSlider = document.getElementById("ai-slider");
const aiValue = document.getElementById("ai-value");
const allowL0Box = document.getElementById("allow-l0");
const telemetryOut = document.getElementById("telemetry-out");
const hoverInfo = document.getElementById("hover-info");

let state = null;
let activeBrush = "river";
let riverPoints = [];
let elevPins = [];
let cityPins = [];
let isDrawing = false;
let sliderTimer = null;

function classifyBiomeColor(elev, moist) {
  if (elev >= 400) return [185, 192, 204];      // alpine_crag
  if (moist < 320) return [214, 180, 110];      // arid_steppe
  if (elev < 120 && moist >= 550) return [96, 175, 92]; // alluvial_valley
  return [46, 125, 68];                         // temperate_woodland
}

function render() {
  if (!state) return;
  const n = state.grid_n;
  const layer = layerSelect.value;
  const img = ctx.createImageData(n, n);

  for (let y = 0; y < n; y++) {
    for (let x = 0; x < n; x++) {
      const idx = (y * n + x) * 4;
      const elev = state.elev[y][x];
      const dh = state.delta_h[y][x];
      const moist = state.moisture[y][x];
      let r = 0, g = 0, b = 0;

      if (layer === "elev") {
        const t = Math.max(0, Math.min(1, elev / 520));
        r = Math.round(30 + 195 * t);
        g = Math.round(65 + 145 * t);
        b = Math.round(45 + 130 * t);
      } else if (layer === "delta_h") {
        const t = Math.max(-1, Math.min(1, dh / 200));
        r = t >= 0 ? 255 : Math.round(255 * (1 + t));
        g = Math.round(255 * (1 - Math.abs(t)));
        b = t <= 0 ? 255 : Math.round(255 * (1 - t));
      } else if (layer === "moisture") {
        const t = Math.max(0, Math.min(1, moist / 1200));
        r = Math.round(190 * (1 - t));
        g = Math.round(120 + 80 * t);
        b = Math.round(60 + 195 * t);
      } else {
        [r, g, b] = classifyBiomeColor(elev, moist);
      }

      if (state.river_mask[y][x] > 0.5) {
        r = 56; g = 189; b = 248;
      } else if (state.aquifer_mask && state.aquifer_mask[y][x] > 0.35 && layer !== "delta_h") {
        r = Math.round(r * 0.5 + 34 * 0.5);
        g = Math.round(g * 0.5 + 211 * 0.5);
        b = Math.round(b * 0.5 + 238 * 0.5);
      }

      img.data[idx] = r;
      img.data[idx + 1] = g;
      img.data[idx + 2] = b;
      img.data[idx + 3] = 255;
    }
  }

  const off = document.createElement("canvas");
  off.width = n;
  off.height = n;
  off.getContext("2d").putImageData(img, 0, 0);
  ctx.imageSmoothingEnabled = false;
  ctx.drawImage(off, 0, 0, canvas.width, canvas.height);

  const scale = canvas.width / n;
  // River spline overlay
  if (riverPoints.length > 1) {
    ctx.strokeStyle = "#38bdf8";
    ctx.lineWidth = 2.5;
    ctx.beginPath();
    riverPoints.forEach(([px, py], i) => {
      const cx = (px + 0.5) * scale;
      const cy = (py + 0.5) * scale;
      if (i === 0) ctx.moveTo(cx, cy);
      else ctx.lineTo(cx, cy);
    });
    ctx.stroke();
  }

  // Trade routes
  const routes = state.telemetry?.trade_routes || [];
  routes.forEach((rt) => {
    ctx.save();
    ctx.strokeStyle = rt.commodity === "iron_ore" ? "#facc15" : "#60a5fa";
    ctx.setLineDash([5, 4]);
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo((rt.from[0] + 0.5) * scale, (rt.from[1] + 0.5) * scale);
    ctx.lineTo((rt.to[0] + 0.5) * scale, (rt.to[1] + 0.5) * scale);
    ctx.stroke();
    ctx.restore();
  });

  // Elevation pins
  elevPins.forEach((ep) => {
    ctx.fillStyle = "#c084fc";
    ctx.fillRect((ep.x + 0.5) * scale - 4, (ep.y + 0.5) * scale - 4, 8, 8);
  });

  // City pins
  cityPins.forEach((p) => {
    ctx.fillStyle = "#f59e0b";
    ctx.beginPath();
    ctx.arc((p.x + 0.5) * scale, (p.y + 0.5) * scale, 6, 0, Math.PI * 2);
    ctx.fill();
    ctx.strokeStyle = "#11161d";
    ctx.lineWidth = 1.5;
    ctx.stroke();
  });

  // Unresolved Tension Hotspots
  const hotspots = state.telemetry?.hotspots || [];
  hotspots.forEach((hs) => {
    ctx.strokeStyle = "#ef4444";
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.arc((hs.x + 0.5) * scale, (hs.y + 0.5) * scale, 12, 0, Math.PI * 2);
    ctx.stroke();
  });
}

function updateTelemetryView(telemetry, persistence) {
  const summary = { ...telemetry };
  delete summary.beliefs;
  telemetryOut.textContent = JSON.stringify({ solver: summary, persistence }, null, 2);
}

async function fetchState() {
  const res = await fetch("/api/state");
  state = await res.json();
  updateTelemetryView(state.telemetry, state.persistence);
  render();
}

async function runSolve() {
  const res = await fetch("/api/solve", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      ai_direction_g: parseFloat(aiSlider.value),
      river_points: riverPoints,
      elev_pins: elevPins,
      pins: cityPins,
      allow_l0_mutation: allowL0Box.checked,
    }),
  });
  state = await res.json();
  updateTelemetryView(state.telemetry, state.persistence);
  render();
}

async function runPersistence(payload) {
  const res = await fetch("/api/persistence", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  state = await res.json();
  updateTelemetryView(state.telemetry, state.persistence);
}

function toGridCoords(evt) {
  const rect = canvas.getBoundingClientRect();
  const n = state ? state.grid_n : 129;
  const gx = Math.floor(((evt.clientX - rect.left) / rect.width) * n);
  const gy = Math.floor(((evt.clientY - rect.top) / rect.height) * n);
  return [Math.max(0, Math.min(n - 1, gx)), Math.max(0, Math.min(n - 1, gy))];
}

canvas.addEventListener("mousedown", (evt) => {
  const [gx, gy] = toGridCoords(evt);
  if (activeBrush === "river") {
    isDrawing = true;
    riverPoints = [[gx, gy]];
  } else if (activeBrush === "ridge") {
    elevPins.push({ x: gx, y: gy, target_elev_m: state.elev[gy][gx] + 220.0, opacity: 1.0 });
    runSolve();
  } else if (activeBrush === "city") {
    cityPins.push({ kind: "settlement_pin", entity: "lake_city", pop: 40000, x: gx, y: gy });
    runSolve();
  }
});

canvas.addEventListener("mousemove", (evt) => {
  const [gx, gy] = toGridCoords(evt);
  if (state) {
    const elev = state.elev[gy][gx].toFixed(1);
    const dh = state.delta_h[gy][gx].toFixed(1);
    const moist = state.moisture[gy][gx].toFixed(0);
    hoverInfo.textContent = `(${gx}, ${gy}) | ${(gx * 0.1).toFixed(1)} km, ${(gy * 0.1).toFixed(1)} km | Elev: ${elev} m (ΔH ${dh} m) | Moist: ${moist} mm/yr`;
  }
  if (isDrawing && activeBrush === "river") {
    const last = riverPoints[riverPoints.length - 1];
    if (!last || last[0] !== gx || last[1] !== gy) {
      riverPoints.push([gx, gy]);
      render();
    }
  }
});

window.addEventListener("mouseup", () => {
  if (isDrawing && activeBrush === "river" && riverPoints.length >= 2) {
    runSolve();
  }
  isDrawing = false;
});

layerSelect.addEventListener("change", render);
allowL0Box.addEventListener("change", runSolve);
aiSlider.addEventListener("input", () => {
  aiValue.textContent = parseFloat(aiSlider.value).toFixed(2);
  clearTimeout(sliderTimer);
  sliderTimer = setTimeout(runSolve, 90);
});

document.getElementById("solve-btn").addEventListener("click", runSolve);
document.getElementById("reset-btn").addEventListener("click", async () => {
  riverPoints = [];
  elevPins = [];
  cityPins = [];
  const res = await fetch("/api/reset", { method: "POST", body: "{}" });
  state = await res.json();
  updateTelemetryView(state.telemetry, state.persistence);
  render();
});

document.querySelectorAll(".pers-btn").forEach((btn) => {
  btn.addEventListener("click", () => runPersistence({ action: btn.dataset.action }));
});
document.querySelectorAll(".time-btn").forEach((btn) => {
  btn.addEventListener("click", () => runPersistence({ action: "advance_time", delta_hours: parseFloat(btn.dataset.hrs) }));
});

document.getElementById("preset-river").addEventListener("click", () => {
  aiSlider.value = "1.0";
  aiValue.textContent = "1.00";
  riverPoints = [[20, 64], [64, 64], [108, 64]];
  runSolve();
});

document.getElementById("preset-desert").addEventListener("click", () => {
  aiSlider.value = "1.0";
  aiValue.textContent = "1.00";
  cityPins = [{ kind: "settlement_pin", entity: "lake_city", pop: 40000, x: 106, y: 64 }];
  runSolve();
});

document.querySelectorAll(".brush-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".brush-btn").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    activeBrush = btn.dataset.brush;
  });
});

fetchState();
