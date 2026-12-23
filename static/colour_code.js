// Colour code (specs/colour_code_spec.md): colour the squares pieces attack, one colour per piece
// type, on whatever board is showing: both modes and the Analyze board. A way of looking, not a
// game: it reads the pieces from chessground and draws an SVG layer between the board and pieces.

const NS = "http://www.w3.org/2000/svg";

// §3. Shades tuned on 2026-12-23 with the dataviz palette checker: every pair stays >= 15 apart
// for protan/deutan vision and >= 16 for normal vision. They differ in lightness on purpose.
export const COLOURS = {
  queen: "#961d00", // red
  rook: "#6813a3", // purple
  bishop: "#66a3e5", // blue
  knight: "#71c17b", // green
  pawn: "#f7e862", // yellow
  king: "#b6671c", // orange: PLACEHOLDER (open question "the king's colour")
};

// PLACEHOLDER (open question "what strongest means"): the most valuable piece first; the king
// last, since it can't safely capture a defended piece. Also the order of dots and slices.
export const STRENGTH = ["queen", "rook", "bishop", "knight", "pawn", "king"];
// "Weakest" (the user's decision, 2026-12-23): the least valuable piece first, so a square a pawn
// covers shows yellow even if the queen covers it too. The king stays last for the same reason.
export const WEAKEST = ["pawn", "knight", "bishop", "rook", "queen", "king"];

// The one attacker a tinted square or a ring shows: strongest, or weakest in the Weakest style.
const pick = (roles, style) =>
  style === "weakest" ? [...roles].sort((a, b) => WEAKEST.indexOf(a) - WEAKEST.indexOf(b))[0] : roles[0];

// Each piece type's dot keeps one place in the square, so position tells pieces apart too.
const DOT_SLOT = { queen: [0, 0], rook: [1, 0], bishop: [2, 0], knight: [0, 1], pawn: [1, 1], king: [2, 1] };

const FILES = "abcdefgh";
const RAYS = {
  bishop: [[1, 1], [1, -1], [-1, 1], [-1, -1]],
  rook: [[1, 0], [-1, 0], [0, 1], [0, -1]],
};
RAYS.queen = [...RAYS.bishop, ...RAYS.rook];
const KNIGHT = [[1, 2], [2, 1], [2, -1], [1, -2], [-1, -2], [-2, -1], [-2, 1], [-1, 2]];
const KING = [[1, 0], [1, 1], [0, 1], [-1, 1], [-1, 0], [-1, -1], [0, -1], [1, -1]];

const key = (f, r) => FILES[f] + (r + 1);
const onBoard = (f, r) => f >= 0 && f < 8 && r >= 0 && r < 8;

// §2. Squares each piece of `color` attacks: { square: [role, role, ...] }. `pieces` maps squares
// ("e4") to { role, color }, as chessground keeps them. Line pieces stop at the first piece hit,
// and that square counts (attacked if an enemy, defended if one's own). Pins don't matter.
export function attacks(pieces, color) {
  const out = {};
  const add = (sq, role) => (out[sq] ??= []).push(role);
  for (const [sq, p] of pieces) {
    if (p.color !== color) continue;
    const f = FILES.indexOf(sq[0]);
    const r = Number(sq[1]) - 1;
    if (p.role === "pawn") {
      const dr = color === "white" ? 1 : -1;
      for (const df of [-1, 1]) if (onBoard(f + df, r + dr)) add(key(f + df, r + dr), "pawn");
    } else if (p.role === "knight" || p.role === "king") {
      for (const [df, dr] of p.role === "knight" ? KNIGHT : KING) {
        if (onBoard(f + df, r + dr)) add(key(f + df, r + dr), p.role);
      }
    } else {
      for (const [df, dr] of RAYS[p.role]) {
        for (let i = 1; onBoard(f + df * i, r + dr * i); i++) {
          const to = key(f + df * i, r + dr * i);
          add(to, p.role);
          if (pieces.has(to)) break; // line of sight
        }
      }
    }
  }
  for (const roles of Object.values(out)) roles.sort((a, b) => STRENGTH.indexOf(a) - STRENGTH.indexOf(b));
  return out;
}

// §7 Threats: everything of `color` that attacks the square `target`, counting batteries. From
// the target outwards along each line, a piece of `color` that attacks along that line counts, and
// so does each line piece of `color` lined up behind it (queen behind bishop, rook behind rook,
// bishop behind a pawn). Knights count from their jump squares. Weakest first (exchange order).
export function threats(pieces, target, color) {
  const f0 = FILES.indexOf(target[0]);
  const r0 = Number(target[1]) - 1;
  const roles = [];
  for (const [df, dr] of KNIGHT) {
    const p = pieces.get(onBoard(f0 + df, r0 + dr) ? key(f0 + df, r0 + dr) : "");
    if (p && p.color === color && p.role === "knight") roles.push("knight");
  }
  const pawnDr = color === "white" ? -1 : 1; // a pawn attacks the target from one rank behind it
  for (const [df, dr] of KING) {
    const diag = df !== 0 && dr !== 0;
    for (let i = 1; onBoard(f0 + df * i, r0 + dr * i); i++) {
      const p = pieces.get(key(f0 + df * i, r0 + dr * i));
      if (!p) continue;
      if (p.color !== color) break;
      const slides = diag ? p.role === "bishop" || p.role === "queen" : p.role === "rook" || p.role === "queen";
      const close = i === 1 && (p.role === "king" || (p.role === "pawn" && diag && dr === pawnDr));
      if (!slides && !close) break;
      roles.push(p.role);
    }
  }
  return roles.sort((a, b) => WEAKEST.indexOf(a) - WEAKEST.indexOf(b));
}

// The Threats view's two tints (§7). The piece on the square is the first cue (yours or theirs);
// the colours differ in lightness as a second one.
export const THREAT = { mine: "#d62828", theirs: "#f6a33b" };

function drawThreat(under, over, x, y, attackers, defenders, isMine) {
  under.append(svgEl("rect", { x, y, width: 1, height: 1, fill: isMine ? THREAT.mine : THREAT.theirs, "fill-opacity": 0.6 }));
  // Attackers: solid dots along the top edge. Defenders: hollow rings along the bottom edge.
  const row = (roles, cy, solid) => {
    const step = Math.min(0.16, 0.9 / roles.length);
    const start = x + 0.5 - (step * (roles.length - 1)) / 2;
    roles.forEach((role, i) => {
      over.append(
        svgEl("circle", {
          cx: start + i * step,
          cy: y + cy,
          r: 0.07,
          fill: solid ? COLOURS[role] : "#f5f5f5",
          stroke: solid ? "#1b1b1b" : COLOURS[role],
          "stroke-width": solid ? 0.022 : 0.045,
        }),
      );
    });
  };
  row(attackers, 0.12, true);
  row(defenders, 0.88, false);
}

// ---------------------------------------------------------------- settings (remembered, §6)

const STORE = "chess_training.colourCode";
const DEFAULTS = { on: false, style: "dots", show: "mine" }; // PLACEHOLDER (open question "defaults")
let settings = { ...DEFAULTS, ...JSON.parse(localStorage.getItem(STORE) || "{}") };

export function getSettings() {
  return { ...settings };
}

export function setSettings(change) {
  settings = { ...settings, ...change };
  localStorage.setItem(STORE, JSON.stringify(settings));
  redraw(true);
}

// ---------------------------------------------------------------- drawing

let cg = null;
let host = null; // the element chessground draws into
let lastDrawn = "";

function svgEl(tag, attrs) {
  const e = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  return e;
}

// Points on the square's edge for a wedge from its centre between two angles (degrees, 0 = right,
// clockwise as on screen). The square is 0..1; corners are included so slices fill it.
function wedge(x, y, a0, a1) {
  const pt = (a) => {
    const t = (a * Math.PI) / 180;
    const dx = Math.cos(t);
    const dy = Math.sin(t);
    const s = 0.5 / Math.max(Math.abs(dx), Math.abs(dy));
    return [x + 0.5 + dx * s, y + 0.5 + dy * s];
  };
  const pts = [[x + 0.5, y + 0.5], pt(a0)];
  for (const c of [-135, -45, 45, 135, 225, 315, 405, 495]) if (c > a0 && c < a1) pts.push(pt(c));
  pts.push(pt(a1));
  return pts.map((p) => p.join(",")).join(" ");
}

function drawSquare(g, x, y, roles, style) {
  if (style === "strongest" || style === "weakest") {
    g.append(svgEl("rect", { x, y, width: 1, height: 1, fill: COLOURS[pick(roles, style)], "fill-opacity": 0.6 }));
  } else if (style === "split") {
    const n = roles.length;
    const step = 360 / n;
    // Start at the top-left corner, so two attackers split the square corner to corner (§4).
    roles.forEach((role, i) => {
      const a0 = -135 + i * step;
      g.append(svgEl("polygon", { points: wedge(x, y, a0, a0 + step), fill: COLOURS[role], "fill-opacity": 0.65 }));
    });
  } else {
    // Dots: one per attacking piece, in its type's place along the square's top and bottom edges,
    // where the pieces leave room. A second piece of the same type sits just beside the first.
    const seen = {};
    for (const role of roles) {
      const [col, row] = DOT_SLOT[role];
      const extra = (seen[role] = (seen[role] ?? -1) + 1);
      const cx = x + 0.2 + col * 0.3 + extra * 0.12;
      const cy = y + (row === 0 ? 0.13 : 0.87);
      g.append(
        svgEl("circle", { cx, cy, r: 0.085, fill: COLOURS[role], stroke: "#1b1b1b", "stroke-width": 0.025 }),
      );
    }
  }
}

function drawRing(g, x, y, roles, style) {
  // §5 "Both": the opponent's attacks as a thin ring in its strongest attacker's colour, or its
  // weakest in the Weakest style.
  g.append(
    svgEl("rect", {
      x: x + 0.06,
      y: y + 0.06,
      width: 0.88,
      height: 0.88,
      fill: "none",
      stroke: COLOURS[pick(roles, style)],
      "stroke-width": 0.06,
      "stroke-opacity": 0.95,
    }),
  );
}

function viewXY(sq, orientation) {
  const f = FILES.indexOf(sq[0]);
  const r = Number(sq[1]) - 1;
  return orientation === "white" ? [f, 7 - r] : [7 - f, r];
}

// Two layers: fills and rings under the pieces (z-index 1; pieces are 2), over the board's
// squares; dots over the pieces (z-index 3), since they sit at the square's edges, where a
// piece's base or top would otherwise hide them.
function layer(container, cls) {
  let el = container.querySelector(`svg.${cls}`);
  if (!el) {
    el = svgEl("svg", { class: cls, viewBox: "0 0 8 8", preserveAspectRatio: "none" });
    container.append(el);
  }
  return el;
}

function layers() {
  const container = host?.querySelector("cg-container");
  return container ? [layer(container, "cc-under"), layer(container, "cc-over")] : null;
}

function redraw(force = false) {
  if (!cg) return;
  const both = layers();
  if (!both) return;
  const [under, over] = both;
  const mine = cg.state.orientation; // the board faces the side the player solves for (§5)
  const theirs = mine === "white" ? "black" : "white";
  const pieces = cg.state.pieces;
  const signature = JSON.stringify([settings, mine, [...pieces].map(([k, p]) => k + p.color[0] + p.role[0] + p.role[1])]);
  if (!force && signature === lastDrawn) return;
  lastDrawn = signature;
  under.replaceChildren();
  over.replaceChildren();
  if (!settings.on) return;
  const fills = svgEl("g", {});
  const dots = svgEl("g", {});
  if (settings.style === "threats") {
    // §7: only squares with a piece that is attacked; both sides at once, so "show" is ignored.
    for (const [sq, p] of pieces) {
      const enemy = p.color === "white" ? "black" : "white";
      const attackers = threats(pieces, sq, enemy);
      if (!attackers.length) continue;
      drawThreat(fills, dots, ...viewXY(sq, mine), attackers, threats(pieces, sq, p.color), p.color === mine);
    }
    under.append(fills);
    over.append(dots);
    return;
  }
  const primary = settings.show === "theirs" ? theirs : mine;
  for (const [sq, roles] of Object.entries(attacks(pieces, primary))) {
    drawSquare(settings.style === "dots" ? dots : fills, ...viewXY(sq, mine), roles, settings.style);
  }
  if (settings.show === "both") {
    for (const [sq, roles] of Object.entries(attacks(pieces, theirs))) drawRing(fills, ...viewXY(sq, mine), roles, settings.style);
  }
  under.append(fills);
  over.append(dots);
}

// Follow every change on the board (§6): moves, replies, Retry, Next, stepping, exploring.
// Chessground changes its DOM on each of these; one redraw per frame at most.
let pending = false;
function schedule() {
  if (pending) return;
  pending = true;
  requestAnimationFrame(() => {
    pending = false;
    redraw();
  });
}

export function attach(board, element) {
  if (cg === board) return;
  cg = board;
  host = element;
  new MutationObserver(schedule).observe(element, { subtree: true, childList: true, attributes: true, attributeFilter: ["style", "class"] });
  schedule();
}
