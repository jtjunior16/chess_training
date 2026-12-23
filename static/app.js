// Board page, two modes (specs/mate_mode_spec.md §1):
// - Find a good move: load a bank position, let the player move, then show the verdict and the
//   acceptable moves (specs/move_acceptance_spec.md §8). All scores come from the server.
// - Checkmate: mate-in-N puzzles from the selected levels. The server judges each move and plays
//   the defender's reply; the solution only reaches the page when the puzzle ends.
import { Chessground } from "https://cdn.jsdelivr.net/npm/chessground@9.2.1/dist/chessground.js";
import * as analysis from "./analysis.js";
import * as colourCode from "./colour_code.js";

const $ = (id) => document.getElementById(id);
const BRUSHES = ["green", "blue", "yellow"]; // arrows for acceptable moves #1, #2, #3
const MORE_BRUSH = "paleGreen"; // the rest of the acceptable set, with "show all"
const SECOND_BRUSH = "red"; // the 2nd-best move in an only-move position: NOT acceptable

let cg = null;
let mode = "best"; // "best" | "mate"
let position = null;
let result = null;
let puzzle = null; // checkmate mode: the current puzzle
let mateFen = null; // its board before the player's next move
let movesSoFar = []; // solution moves played so far (player + defender), UCI
let mateOver = false;
let autoNextDelay = 1500; // ms after a solve, from /api/mate/levels (config mate_mode)
let autoNextTimer = null;
let boardToken = 0; // bumped on every reset, so a reply that arrives late is ignored

// Retry (the user's request, 2026-12-21): put the current puzzle or position back at its start.
// It reuses what the page already has, so no new fetch. Greyed out until the first move.
function setRetry(enabled) {
  $("retry").disabled = !enabled;
}

// Engine analysis (specs/analysis_spec.md): the Analyze button appears once the move is judged
// (§1) and offers what to analyse; Next, Retry and a mode switch end it (§7).
let analyzeWith = null; // { startFen, beforeFen, yourMove, pov } for analysis.start

function offerAnalysis(options) {
  analyzeWith = options;
  $("analyze").hidden = false;
  $("analyze").disabled = false;
}

function endAnalysis() {
  analysis.stop();
  analyzeWith = null;
  $("analyze").hidden = true;
}

function retry() {
  endAnalysis();
  cancelAutoNext();
  if (mode === "mate" && puzzle) startMate();
  else if (mode === "best" && position) showPosition();
}

// Auto-next (the user's request, 2026-12-18): after a solve, load the next puzzle on its own.
// A wrong move never moves on by itself: the solution stays up until "Next puzzle".
// "Show the mate-in number" (the user's request, 2026-12-23): when off, the page hides N while the
// puzzle runs (a class on <body> switches each text to its N-free version) and says it once the
// puzzle ends. The level checkboxes are unaffected. Remembered in this browser.
const SHOW_N_KEY = "chess_training.showMateNumber";

function applyShowMateNumber() {
  document.body.classList.toggle("hide-mate-n", !$("show-mate-n").checked);
}

// A text with N, and its version without; CSS shows one or the other.
const withN = (shown, hidden) =>
  `<span class="mate-n">${shown}</span><span class="mate-alt">${hidden}</span>`;

function cancelAutoNext() {
  clearTimeout(autoNextTimer);
  autoNextTimer = null;
}

function formatScore(m) {
  // Scores are from the mover's point of view (the side to move).
  if (m.score_mate !== null) return m.score_mate > 0 ? `mate in ${m.score_mate}` : `mated in ${-m.score_mate}`;
  const pawns = m.score_cp / 100;
  return (pawns > 0 ? "+" : "") + pawns.toFixed(2);
}

function escapeHtml(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
}

const arrow = (m, brush) => ({ orig: m.uci.slice(0, 2), dest: m.uci.slice(2, 4), brush });

// fetch + JSON that never throws: errors (including non-JSON ones, e.g. a plain-text 500)
// come back as { ok: false, error }.
async function fetchJson(url, options) {
  try {
    const res = await fetch(url, options);
    const text = await res.text();
    let data = null;
    try {
      data = JSON.parse(text);
    } catch {
      /* not JSON */
    }
    if (res.ok && data) return { ok: true, data };
    return { ok: false, error: data?.detail ?? `${res.status} ${res.statusText}` };
  } catch (e) {
    return { ok: false, error: `cannot reach the server (${e.message})` };
  }
}

async function loadPosition() {
  endAnalysis();
  setRetry(false);
  // ?id=123 in the page URL serves that bank position (handy for checking one).
  const id = new URLSearchParams(location.search).get("id");
  const got = await fetchJson(id ? `/api/position?id=${encodeURIComponent(id)}` : "/api/position");
  if (!got.ok) {
    $("prompt").textContent = `Error: ${got.error}. Press "Next position" to try again.`;
    return;
  }
  position = got.data;
  showPosition();
}

function showPosition() {
  boardToken++;
  setRetry(false);
  result = null;

  $("result").hidden = true;
  $("result").innerHTML = "";
  $("show-all-label").hidden = true;
  $("show-all").checked = false;

  $("meta").textContent = [position.phase, position.opening].filter(Boolean).join(" · ");
  // A badge in the side's own colour, so it's clear at a glance who the player is.
  const side = document.createElement("span");
  side.className = `turn turn-${position.turn}`;
  side.textContent = `${position.turn === "white" ? "White" : "Black"} to move`;
  $("prompt").replaceChildren(side);

  const config = {
    fen: position.fen,
    orientation: position.turn,
    turnColor: position.turn,
    lastMove: undefined,
    movable: {
      free: false,
      color: position.turn,
      dests: new Map(Object.entries(position.dests)),
      showDests: true,
      events: { after: onMove },
    },
    drawable: { autoShapes: [] },
  };
  if (cg) cg.set(config);
  else {
    cg = Chessground($("board"), config);
    colourCode.attach(cg, $("board"));
  }
}

function onMove(orig, dest) {
  if (analysis.isActive()) return analysis.onMove(orig, dest);
  return mode === "mate" ? onMateMove(orig, dest) : onBestMove(orig, dest);
}

async function onBestMove(orig, dest) {
  const token = boardToken;
  setRetry(true);
  cg.set({ movable: { color: undefined, dests: new Map() } }); // lock the board
  $("result").hidden = false;
  $("result").textContent = "Checking…";

  const got = await fetchJson("/api/move", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ position_id: position.id, move: orig + dest }),
  });
  if (token !== boardToken) return; // retried while waiting
  if (!got.ok) {
    $("result").textContent = `Error: ${got.error}`;
    return;
  }
  result = got.data;
  showResult();
  offerAnalysis({ startFen: position.fen, beforeFen: position.fen, yourMove: result.player.uci, pov: position.turn });
}

function drawArrows() {
  const showAll = $("show-all").checked;
  const moves = showAll ? result.acceptable : result.arrows;
  const shapes = moves.map((m, i) => arrow(m, BRUSHES[i] ?? MORE_BRUSH));
  if (result.second_best) shapes.push(arrow(result.second_best, SECOND_BRUSH));
  cg.setAutoShapes(shapes);
}

function showResult() {
  const v = result.verdict;
  const rows = result.arrows
    .map((m, i) => `<li class="${BRUSHES[i]}"><b>${escapeHtml(m.san)}</b> ${formatScore(m)}</li>`)
    .join("");
  const second = result.second_best
    ? `<p class="second">Red arrow, not acceptable: <b>${escapeHtml(result.second_best.label)}</b>
       (${formatScore(result.second_best)}).</p>`
    : "";

  $("result").innerHTML = `
    <p class="verdict ${v.acceptable ? "good" : "bad"}"><b>${escapeHtml(v.san)}</b>: ${escapeHtml(v.text)}</p>
    <p class="small">Your move: ${formatScore(result.player)}</p>
    <p>${escapeHtml(result.count_text)}.</p>
    <ol class="top">${rows}</ol>
    ${second}`;

  const more = result.acceptable.length > result.arrows.length;
  $("show-all-label").hidden = !more;
  $("show-all-text").textContent = `Show all ${result.acceptable.length} acceptable moves`;
  drawArrows();
}

// ---------------------------------------------------------------- checkmate mode

const sideName = (turn) => (turn === "white" ? "White" : "Black");
const squares = (uci) => [uci.slice(0, 2), uci.slice(2, 4)];

async function loadLevels() {
  const got = await fetchJson("/api/mate/levels");
  if (!got.ok) {
    $("levels").append(`Error: ${got.error}`);
    return;
  }
  for (const lv of got.data.levels) {
    const label = document.createElement("label");
    const box = document.createElement("input");
    box.type = "checkbox";
    box.value = lv.level;
    box.checked = got.data.default_levels.includes(lv.level);
    label.append(box, ` ${lv.label}`);
    $("levels").append(label);
  }
  autoNextDelay = got.data.auto_next_delay_ms ?? autoNextDelay;
}

const selectedLevels = () =>
  [...$("levels").querySelectorAll("input:checked")].map((b) => b.value);

function setBoard(fen, turn, dests, lastMove) {
  const config = {
    fen,
    orientation: puzzle ? puzzle.turn : turn,
    turnColor: turn,
    lastMove,
    movable: {
      free: false,
      color: dests ? turn : undefined,
      dests: new Map(Object.entries(dests ?? {})),
      showDests: true,
      events: { after: onMove },
    },
    drawable: { autoShapes: [] },
  };
  if (cg) cg.set(config);
  else {
    cg = Chessground($("board"), config);
    colourCode.attach(cg, $("board"));
  }
}

async function loadMate() {
  endAnalysis();
  cancelAutoNext();
  setRetry(false);
  $("result").hidden = true;
  $("result").innerHTML = "";
  $("meta").textContent = "";
  const levels = selectedLevels();
  if (!levels.length) {
    $("prompt").textContent = 'Select at least one level, then press "Next puzzle".';
    return;
  }
  const got = await fetchJson(`/api/mate/next?levels=${levels.join(",")}`);
  if (!got.ok) {
    $("prompt").textContent = `Error: ${got.error}. Press "Next puzzle" to try again.`;
    return;
  }
  puzzle = got.data;
  startMate();
}

function startMate() {
  boardToken++;
  setRetry(false);
  $("result").hidden = true;
  $("result").innerHTML = "";
  mateFen = puzzle.fen;
  movesSoFar = [];
  mateOver = false;

  // PLACEHOLDER (open question "What the page shows before a move"): side to move and
  // "Mate in N", with the exact N for 5+ puzzles.
  $("meta").textContent = puzzle.last_move_san ? `Last move: ${puzzle.last_move_san}` : "";
  const badge = document.createElement("span");
  badge.className = `turn turn-${puzzle.turn}`;
  badge.innerHTML = `${sideName(puzzle.turn)} to move: ${withN(`Mate in ${puzzle.mate_in}`, "find the checkmate")}`;
  $("prompt").replaceChildren(badge);
  setBoard(puzzle.fen, puzzle.turn, puzzle.dests);
}

async function onMateMove(orig, dest) {
  if (mateOver) return;
  const token = boardToken;
  setRetry(true);
  cg.set({ movable: { color: undefined, dests: new Map() } }); // lock the board
  $("result").hidden = false;
  $("result").textContent = "Checking…";
  const got = await fetchJson("/api/mate/move", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    // The server picks a promotion piece (mate.promotion_for placeholder).
    body: JSON.stringify({ puzzle_id: puzzle.id, moves_so_far: movesSoFar, move: orig + dest }),
  });
  if (token !== boardToken) return; // retried while waiting
  if (!got.ok) {
    $("result").textContent = `Error: ${got.error}`;
    setBoard(mateFen, puzzle.turn, null); // stays locked; "Next puzzle" moves on
    return;
  }
  const r = got.data;
  const opponent = puzzle.turn === "white" ? "black" : "white";
  if (r.status === "correct") {
    movesSoFar.push(r.move.uci, r.reply.uci);
    $("result").innerHTML = `<p class="verdict good"><b>${escapeHtml(r.move.san)}</b>: correct.
      ${sideName(opponent)} replies <b>${escapeHtml(r.reply.san)}</b>.</p>
      <p class="small">${withN(`Mate in ${r.moves_left} more.`, "Keep going.")}</p>`;
    // Let the player's move land before the reply is played.
    setTimeout(() => {
      if (token !== boardToken) return;
      mateFen = r.fen;
      setBoard(r.fen, puzzle.turn, r.dests, squares(r.reply.uci));
    }, 350);
    return;
  }
  mateOver = true;
  // The puzzle is over, so N is no secret now: the prompt shows it whatever the setting.
  $("prompt").querySelector(".turn").textContent = `${sideName(puzzle.turn)} to move: Mate in ${puzzle.mate_in}`;
  offerAnalysis({ startFen: puzzle.fen, beforeFen: mateFen, yourMove: r.move.uci, pov: puzzle.turn });
  if (r.status === "solved") {
    // PLACEHOLDER (open question "What the page shows after a solve"): "Solved" and the moves.
    setBoard(r.fen, opponent, null, squares(r.move.uci));
    $("result").innerHTML = `<p class="verdict good"><b>Solved!</b>${withN("", ` It was a mate in ${puzzle.mate_in}.`)}</p>
      <p class="line">${escapeHtml(r.moves_played)}</p>`;
    if ($("auto-next").checked) {
      const solved = puzzle.id;
      $("result").insertAdjacentHTML("beforeend", '<p class="small">Next puzzle in a moment…</p>');
      autoNextTimer = setTimeout(() => {
        if (mode === "mate" && puzzle && puzzle.id === solved) loadMate();
      }, autoNextDelay);
    }
    return;
  }
  // PLACEHOLDER (open question "After a wrong move"): the puzzle ends and shows the solution.
  setBoard(r.fen, puzzle.turn, null);
  cg.setAutoShapes([{ orig: r.expected.uci.slice(0, 2), dest: r.expected.uci.slice(2, 4), brush: "green" }]);
  $("result").innerHTML = `<p class="verdict bad"><b>${escapeHtml(r.move.san)}</b>: not the
    solution. The right move was <b>${escapeHtml(r.expected.san)}</b> (green arrow).${withN("", ` It was a mate in ${puzzle.mate_in}.`)}</p>
    <p>Solution: <span class="line">${escapeHtml(r.solution_text)}</span></p>`;
}

// ---------------------------------------------------------------- modes

function setMode(next) {
  endAnalysis();
  cancelAutoNext();
  mode = next;
  for (const [id, m] of [["mode-best", "best"], ["mode-mate", "mate"]]) {
    $(id).classList.toggle("active", mode === m);
    $(id).setAttribute("aria-pressed", String(mode === m));
  }
  $("levels").hidden = mode !== "mate";
  $("show-mate-n-label").hidden = mode !== "mate";
  $("auto-next-label").hidden = mode !== "mate";
  $("show-all-label").hidden = true;
  $("title").textContent = mode === "mate" ? "Find the checkmate" : "Find the best move";
  $("next").textContent = mode === "mate" ? "Next puzzle" : "Next position";
  puzzle = null;
  if (mode === "mate") loadMate();
  else loadPosition();
}

$("mode-best").addEventListener("click", () => mode !== "best" && setMode("best"));
$("mode-mate").addEventListener("click", () => mode !== "mate" && setMode("mate"));
$("show-all").addEventListener("change", () => result && drawArrows());
$("auto-next").addEventListener("change", () => !$("auto-next").checked && cancelAutoNext());
$("show-mate-n").checked = localStorage.getItem(SHOW_N_KEY) !== "false"; // on unless turned off
applyShowMateNumber();
$("show-mate-n").addEventListener("change", () => {
  localStorage.setItem(SHOW_N_KEY, String($("show-mate-n").checked));
  applyShowMateNumber();
});
// Colour code controls (specs/colour_code_spec.md); the settings live in colour_code.js.
function showColourCodeSettings() {
  const cc = colourCode.getSettings();
  $("cc-on").checked = cc.on;
  $("cc-style").value = cc.style;
  $("cc-show").value = cc.show;
  $("cc-style").disabled = !cc.on;
  $("cc-show").disabled = !cc.on || cc.style === "threats"; // Threats shows both sides (§7)
}
showColourCodeSettings();
for (const [id, field] of [["cc-on", "on"], ["cc-style", "style"], ["cc-show", "show"]]) {
  $(id).addEventListener("change", () => {
    colourCode.setSettings({ [field]: id === "cc-on" ? $(id).checked : $(id).value });
    showColourCodeSettings();
  });
}
$("retry").addEventListener("click", retry);
$("analyze").addEventListener("click", () => {
  if (!analyzeWith || analysis.isActive()) return;
  cancelAutoNext(); // the player wants to look, so don't move on
  $("analyze").disabled = true;
  analysis.start(cg, analyzeWith);
});
$("next").addEventListener("click", () => {
  cancelAutoNext();
  if (location.search) history.replaceState(null, "", location.pathname); // leave ?id= behind
  if (mode === "mate") loadMate();
  else loadPosition();
});
loadLevels();
loadPosition();
