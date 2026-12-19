// Reports tab (specs/reports_spec.md): which piece type moves at each move number.
// The API sends counts per side; shares are computed here, so every view and the colour filter
// use the same numbers. Read-only: nothing on this page changes data.
/* global Chart */

const $ = (id) => document.getElementById(id);

// Colours follow the piece, never its rank (a filtered-out piece doesn't repaint the rest):
// the validated categorical slots 1-7, dark steps, on the validated dark surface #191919.
const COLOURS = {
  Pawn: "#338ced",
  Knight: "#e76624",
  Bishop: "#00a888",
  Rook: "#d28e05",
  Queen: "#e24d8b",
  King: "#0aac23",
  Castle: "#9887ef",
};
const INK = { primary: "#efefef", secondary: "#9c9c9c", grid: "#303030", axis: "#474747", surface: "#191919" };
// Sequential blue for the heatmap, dark (near the surface, ~0%) to light (most).
const RAMP = ["#0e3d7e", "#0f4a96", "#1757ac", "#1b64be", "#2370cd", "#257de0", "#338ced",
  "#519ced", "#6aabf1", "#84b9f3", "#9dc8f7", "#b6d5f8", "#cce3fd"];
const RAMP_DARK_TEXT_FROM = 8; // steps from #6aabf1 up are light: dark text on them

const state = { source: "games", colour: "both", view: "lines", pieces: null };
const reports = {}; // source -> API payload
let chart = null;

async function fetchReport(source) {
  if (reports[source]) return { ok: true, data: reports[source] };
  try {
    const res = await fetch(`/api/reports/piece-by-move?source=${encodeURIComponent(source)}`);
    const body = await res.json().catch(() => null);
    if (!res.ok) return { ok: false, error: body?.detail ?? `${res.status} ${res.statusText}` };
    reports[source] = body;
    return { ok: true, data: body };
  } catch (e) {
    return { ok: false, error: `cannot reach the server (${e.message})` };
  }
}

// Counts for the chosen colour. "Both" (spec placeholder) pools the two sides per move number.
function shares(report, colour) {
  const sides = colour === "both" ? ["white", "black"] : [colour];
  const n = report.moves.map((_, i) => sides.reduce((t, s) => t + report.sides[s].n[i], 0));
  const pct = {};
  for (const p of report.pieces) {
    pct[p] = report.moves.map((_, i) => {
      const c = sides.reduce((t, s) => t + report.sides[s].counts[p][i], 0);
      return n[i] ? (100 * c) / n[i] : null;
    });
  }
  return { n, pct };
}

const selectedPieces = (report) => report.pieces.filter((p) => state.pieces.has(p));
const fmt = (v, digits = 1) => (v === null ? "–" : `${v.toFixed(digits)}%`);
const moveLabel = (m) => (state.colour === "both" ? `Move ${m}` : `${state.colour === "white" ? "White" : "Black"} move ${m}`);

// ---------------------------------------------------------------- Chart.js views

// A vertical hairline at the hovered move: the reader aims at a move, not at a 2px line.
const crosshair = {
  id: "crosshair",
  afterDatasetsDraw(c) {
    const active = c.tooltip?.getActiveElements?.() ?? [];
    if (!active.length || c.config.type !== "line") return;
    const x = active[0].element.x;
    const { top, bottom } = c.chartArea;
    c.ctx.save();
    c.ctx.strokeStyle = INK.axis;
    c.ctx.lineWidth = 1;
    c.ctx.beginPath();
    c.ctx.moveTo(x, top);
    c.ctx.lineTo(x, bottom);
    c.ctx.stroke();
    c.ctx.restore();
  },
};

// Direct labels at the line ends, only when 4 or fewer lines show (otherwise the legend carries it).
const endLabels = {
  id: "endLabels",
  afterDatasetsDraw(c) {
    if (c.config.type !== "line" || c.data.datasets.length > 4) return;
    const { ctx } = c;
    ctx.save();
    ctx.font = "12px system-ui, sans-serif";
    ctx.fillStyle = INK.primary;
    ctx.textBaseline = "middle";
    const placed = [];
    c.data.datasets.forEach((ds, i) => {
      const pts = c.getDatasetMeta(i).data;
      const last = [...pts].reverse().find((p) => !p.skip);
      if (!last) return;
      let y = last.y;
      while (placed.some((py) => Math.abs(py - y) < 14)) y += 14; // keep labels apart
      placed.push(y);
      ctx.fillText(ds.label, last.x + 8, y);
    });
    ctx.restore();
  },
};

function baseOptions(n) {
  return {
    responsive: true,
    maintainAspectRatio: false,
    animation: false,
    layout: { padding: { right: 64 } },
    scales: {
      x: {
        grid: { display: false },
        border: { color: INK.axis },
        ticks: { color: INK.secondary },
        title: { display: true, text: "Move number", color: INK.secondary },
      },
      y: {
        min: 0,
        max: 100,
        grid: { color: INK.grid },
        border: { display: false },
        ticks: { color: INK.secondary, callback: (v) => `${v}%`, stepSize: 25 },
        title: { display: true, text: "Share of moves", color: INK.secondary },
      },
    },
    plugins: {
      legend: {
        position: "top",
        align: "start",
        labels: { color: INK.secondary, usePointStyle: true, boxWidth: 18 },
      },
      tooltip: {
        backgroundColor: "#0b0b0b",
        titleColor: INK.primary,
        bodyColor: INK.primary,
        footerColor: INK.secondary,
        usePointStyle: true,
        callbacks: {
          title: (items) => moveLabel(items[0].label),
          // Values lead, labels follow.
          label: (item) => ` ${fmt(item.raw)}   ${item.dataset.label}`,
          footer: (items) => `Based on ${n[items[0].dataIndex].toLocaleString()} moves`,
        },
      },
    },
  };
}

function drawChart(report) {
  const { n, pct } = shares(report, state.colour);
  const pieces = selectedPieces(report);
  const stacked = state.view === "stacked";
  const last = pieces.length - 1;
  const datasets = pieces.map((p, i) => ({
    label: p,
    data: pct[p],
    borderColor: stacked ? INK.surface : COLOURS[p],
    backgroundColor: COLOURS[p],
    ...(stacked
      ? {
          // 2px surface gap between segments; 4px rounded end on the top segment only.
          borderWidth: { top: 2 },
          borderSkipped: "bottom",
          borderRadius: i === last ? { topLeft: 4, topRight: 4 } : 0,
          maxBarThickness: 24,
          pointStyle: "rect",
        }
      : {
          borderWidth: 2,
          pointRadius: 4,
          pointHoverRadius: 5,
          pointBorderColor: INK.surface,
          pointBorderWidth: 2,
          pointStyle: "line",
          tension: 0,
          spanGaps: true,
        }),
  }));
  const options = baseOptions(n);
  if (stacked) {
    options.scales.x.stacked = true;
    options.scales.y.stacked = true;
    options.layout.padding.right = 8;
    options.interaction = { mode: "nearest", intersect: true };
    options.plugins.legend.labels.pointStyle = "rect";
  } else {
    options.interaction = { mode: "index", intersect: false };
    options.plugins.legend.labels.pointStyle = "line";
  }
  if (chart) chart.destroy();
  chart = new Chart($("chart"), {
    type: stacked ? "bar" : "line",
    data: { labels: report.moves, datasets },
    options,
    plugins: [crosshair, endLabels],
  });
  $("chart").setAttribute(
    "aria-label",
    `${stacked ? "Stacked bars" : "Line chart"}: share of moves by piece type for move numbers 1 to ${report.moves.length}. The heatmap view lists every value.`,
  );
}

// ---------------------------------------------------------------- heatmap table

function rampStep(v, max) {
  if (v === null || max <= 0) return 0;
  return Math.min(RAMP.length - 1, Math.round((v / max) * (RAMP.length - 1)));
}

function drawHeatmap(report) {
  const { n, pct } = shares(report, state.colour);
  const pieces = selectedPieces(report);
  const max = Math.max(0, ...pieces.flatMap((p) => pct[p].filter((v) => v !== null)));
  const table = $("heatmap");
  table.replaceChildren();

  const head = table.createTHead().insertRow();
  const corner = document.createElement("th");
  corner.textContent = state.colour === "both" ? "Move" : `${state.colour === "white" ? "White" : "Black"} move`;
  head.append(corner);
  for (const m of report.moves) {
    const th = document.createElement("th");
    th.scope = "col";
    th.textContent = m;
    head.append(th);
  }
  const body = table.createTBody();
  for (const p of pieces) {
    const row = body.insertRow();
    const th = document.createElement("th");
    th.scope = "row";
    const key = document.createElement("span");
    key.className = "key";
    key.style.background = COLOURS[p];
    th.append(key, document.createTextNode(p));
    row.append(th);
    pct[p].forEach((v, i) => {
      const td = row.insertCell();
      const step = rampStep(v, max);
      td.style.background = v === null ? "transparent" : RAMP[step];
      td.style.color = step >= RAMP_DARK_TEXT_FROM ? "#0b0b0b" : INK.primary;
      td.textContent = v === null ? "–" : `${Math.round(v)}%`;
      td.tabIndex = 0; // the same detail on keyboard focus as on hover
      td.title = `${moveLabel(report.moves[i])}: ${p} ${fmt(v)} of ${n[i].toLocaleString()} moves`;
    });
  }
  const foot = table.createTFoot().insertRow();
  const label = document.createElement("th");
  label.scope = "row";
  label.textContent = "Moves counted";
  foot.append(label);
  for (const v of n) foot.insertCell().textContent = v.toLocaleString();
  $("scale-max").textContent = `${Math.round(max)}%`;
}

// ---------------------------------------------------------------- page

function render() {
  const report = reports[state.source];
  if (!report) return;
  const pieces = selectedPieces(report);
  $("caption").textContent = report.description;
  const notes = [];
  if (state.colour === "both") notes.push("Both colours: White's and Black's moves pooled for each move number.");
  if (state.view === "stacked" && pieces.length < report.pieces.length)
    notes.push("Each bar shows shares of all moves, so with pieces hidden it stops short of 100%.");
  if (!pieces.length) notes.push("Select at least one piece.");
  $("note").textContent = notes.join(" ");

  const heat = state.view === "heatmap";
  $("heatmap-wrap").hidden = !heat;
  $("chart-wrap").hidden = heat;
  if (heat) drawHeatmap(report);
  else drawChart(report);
}

async function load() {
  document.querySelector(".viz-card").classList.add("loading"); // keep the frame while loading
  const got = await fetchReport(state.source);
  document.querySelector(".viz-card").classList.remove("loading");
  if (!got.ok) {
    $("caption").textContent = `Error: ${got.error}`;
    return;
  }
  if (!state.pieces) {
    state.pieces = new Set(got.data.pieces); // default: every piece type
    for (const p of got.data.pieces) {
      const label = document.createElement("label");
      const box = document.createElement("input");
      box.type = "checkbox";
      box.name = "piece";
      box.value = p;
      box.checked = true;
      const key = document.createElement("span");
      key.className = "key";
      key.style.background = COLOURS[p];
      label.append(box, key, document.createTextNode(p));
      $("pieces").append(label);
    }
  }
  render();
}

$("filters").addEventListener("change", (e) => {
  const { name, value, checked } = e.target;
  if (name === "piece") {
    if (checked) state.pieces.add(value);
    else state.pieces.delete(value);
    render();
  } else if (name === "source") {
    state.source = value;
    load();
  } else if (name in state) {
    state[name] = value;
    render();
  }
});

load();
