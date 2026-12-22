// Engine analysis after a move, on request (specs/analysis_spec.md).
// The page calls start() when the player presses Analyze after their move is judged, and stop()
// on Next, Retry or a mode switch (§7). While active, the board's moves come here (§6).
// Stockfish runs on the server (POST /api/analyse); verdicts never use it.

const panel = () => document.getElementById("analysis");

let cg = null;
let opts = null; // { startFen, beforeFen, yourMove, pov }
let root = "after"; // "after" (your move) | "start" (§3)
let current = null; // the server's reply for the analysed position
let explored = false; // the player has moved pieces since the root (§6)
let selected = 0; // the selected line (§5)
let step = 0; // plies into the selected line shown on the board (0 = the analysed position)
let token = 0; // bumped on every new request and on stop(), so late replies are dropped
let busy = false;

export const isActive = () => opts !== null;

export function start(board, options) {
  cg = board;
  opts = options;
  panel().hidden = false;
  showRoot("after");
}

export function stop() {
  token++;
  opts = null;
  current = null;
  panel().hidden = true;
  panel().replaceChildren();
}

// A move made on the board while analysing: explore it (§6). Only at step 0 is the board movable.
export function onMove(orig, dest) {
  if (!current) return;
  explored = true;
  analyse(current.fen, orig + dest);
}

function showRoot(which) {
  root = which;
  explored = false;
  if (which === "after" && opts.yourMove) analyse(opts.beforeFen, opts.yourMove);
  else analyse(which === "after" ? opts.beforeFen : opts.startFen, null);
}

async function analyse(fen, move) {
  const mine = ++token;
  busy = true;
  cg.set({ movable: { color: undefined, dests: new Map() } });
  render();
  let reply;
  try {
    const res = await fetch("/api/analyse", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ fen, move, pov: opts.pov }),
    });
    const body = await res.json().catch(() => ({ detail: `HTTP ${res.status}` }));
    reply = res.ok ? body : { error: body.detail ?? `HTTP ${res.status}` };
  } catch (err) {
    reply = { error: err.message };
  }
  if (mine !== token) return; // stopped, or a newer request went out
  busy = false;
  if (reply.error) {
    render(reply.error);
    showBoard();
    return;
  }
  current = reply;
  selected = 0;
  step = 0;
  render();
  showBoard();
}

// ---------------------------------------------------------------- board

const squares = (uci) => [uci.slice(0, 2), uci.slice(2, 4)];

function showBoard() {
  if (!current) return;
  const line = current.lines[selected];
  const atRoot = step === 0;
  const shown = atRoot ? null : line.moves[step - 1];
  const next = line?.moves[step];
  const lastMove = shown ? squares(shown.uci) : current.played ? squares(current.played.uci) : undefined;
  cg.set({
    fen: shown ? shown.fen : current.fen,
    turnColor: shown ? turnAfter(shown.fen) : current.turn,
    lastMove,
    movable: atRoot && !busy
      ? { free: false, color: current.turn, dests: new Map(Object.entries(current.dests)) }
      : { color: undefined, dests: new Map() },
  });
  cg.setAutoShapes(next ? [{ orig: next.uci.slice(0, 2), dest: next.uci.slice(2, 4), brush: "blue" }] : []);
}

const turnAfter = (fen) => (fen.split(" ")[1] === "w" ? "white" : "black");

// ---------------------------------------------------------------- panel

function scoreText(line) {
  // From the player's view (open question "which way scores read", placeholder).
  if (line.score_mate !== null) {
    return line.score_mate > 0 ? `mate in ${line.score_mate}` : `mated in ${-line.score_mate}`;
  }
  const pawns = line.score_cp / 100;
  return (pawns > 0 ? "+" : "") + pawns.toFixed(2);
}

// SAN with move numbers: "12. Nf3 Nc6 13. d4" or "12... Nc6 13. d4".
function numbered(fen, moves) {
  const parts = fen.split(" ");
  let white = parts[1] === "w";
  let n = Number(parts[5]) || 1;
  return moves.map((m, i) => {
    const prefix = white ? `${n}. ` : i === 0 ? `${n}... ` : "";
    if (!white) n++;
    white = !white;
    return { ...m, label: prefix + m.san };
  });
}

function el(tag, attrs = {}, ...children) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") e.className = v;
    else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (v !== false && v !== undefined) e.setAttribute(k, v === true ? "" : v);
  }
  e.append(...children);
  return e;
}

function render(error) {
  const p = panel();
  if (!opts) return;
  const rootButton = (which, text) =>
    el(
      "button",
      {
        type: "button",
        class: `root${root === which && !explored ? " active" : ""}`,
        "aria-pressed": String(root === which && !explored),
        onclick: () => !busy && showRoot(which),
      },
      text,
    );
  const head = el(
    "div",
    { class: "analysis-head" },
    el("b", {}, "Engine analysis"),
    el("span", { class: "small" }, current?.depth ? ` depth ${current.depth} · scores from your view` : " scores from your view"),
  );
  const roots = el(
    "div",
    { class: "roots" },
    rootButton("after", opts.yourMove ? "After your move" : "Your position"),
    rootButton("start", "Start position"),
  );
  const body = [];
  if (busy) body.push(el("p", { class: "small" }, "Analysing…"));
  else if (error) body.push(el("p", { class: "verdict bad" }, `Analysis failed: ${error}`));
  else if (current?.game_over) body.push(el("p", {}, el("b", {}, current.game_over), "."));
  else if (current) {
    const list = el("ol", { class: "lines" });
    current.lines.forEach((line, i) => {
      const moves = numbered(current.fen, line.moves).map((m, k) =>
        el("span", { class: i === selected && k === step - 1 ? "ply here" : "ply" }, m.label),
      );
      list.append(
        el(
          "li",
          {
            class: i === selected ? "selected" : "",
            onclick: () => {
              selected = i;
              step = 0;
              render();
              showBoard();
            },
          },
          el("span", { class: "score" }, scoreText(line)),
          " ",
          ...moves.flatMap((m) => [m, " "]),
        ),
      );
    });
    const line = current.lines[selected];
    const total = line ? line.moves.length : 0;
    const go = (d) => {
      step = Math.min(total, Math.max(0, step + d));
      render();
      showBoard();
    };
    body.push(
      list,
      el(
        "div",
        { class: "stepper" },
        el("button", { type: "button", "aria-label": "Back one move", title: "Back one move", disabled: step === 0, onclick: () => go(-1) }, "◀"),
        el("span", { class: "small" }, `${step} / ${total}`),
        el("button", { type: "button", "aria-label": "Forward one move", title: "Forward one move", disabled: step >= total, onclick: () => go(1) }, "▶"),
      ),
      el("p", { class: "small" }, step === 0 ? "Move a piece to explore from here." : "Step back to the start of the line to move pieces."),
    );
  }
  if (explored && !busy) {
    body.push(
      el("button", { type: "button", class: "back", onclick: () => showRoot(root) }, root === "after" ? "Back to your move" : "Back to the start position"),
    );
  }
  p.replaceChildren(head, roots, ...body);
}
