# Feature spec: Engine analysis after a move

**Last revised:** 2026-12-22T14:14-08:00

**Status: in progress** (everything under Decided is built; the open questions run on their placeholders; written in the dev tab from the user's request and decision of 2026-12-22)

> For Claude Code. The user decided this spec in the dev tab, not the design chat (the user's choice, 2026-12-22). The design chat may refine it later. Implement what's under **Decided**. Do **not** pick answers for anything under **Open questions**: use the stated placeholder, make it easy to change, and flag it. Record each decision below in the project's decision log (Question → Choice → Why).

## Summary
After a move is judged, the player can press **Analyze** to see how the game would go on. Stockfish runs live and shows the best continuations from the position after the player's move, or from the puzzle's start. The player can step through a line on the board, or move pieces to explore and get a new analysis. It is optional: it never runs unless the player asks, and never before the player's move.

## Decided (by the user, 2026-12-22)

### 1. Only on request, only after the move
- An **Analyze** button appears once the player's move is judged:
  - **Find a good move:** after the verdict.
  - **Checkmate:** after the puzzle ends (solved, or a wrong move).
- Nothing runs until it is pressed. Before the player's move there is no button, so the engine can't give the answer away.
- This narrows an earlier rule. "No engine runs while playing" (position_pipeline_spec §6) still holds while the player is solving. The live engine runs only after the move, on request. Verdicts still come only from the stored scores.

### 2. Both modes
The analysis works the same in both modes.

### 3. Two starting points
- **After your move:** the position after the player's move. This answers "what happens after what I played?", for a wrong move too.
- **Start position:** the position the player was asked to solve.
  - Find a good move: the position before the move.
  - Checkmate: the puzzle's first position, so the analysis shows the engine's whole line.
- The analysis opens on **After your move**. A toggle switches between the two.

### 4. What it shows
- The engine's best lines from the analysed position. Each line shows its score and its moves in SAN.
- If the position is already over (checkmate or stalemate), the panel says so and shows no lines.

### 5. Stepping through a line
- ◀ ▶ buttons play the selected line forward and back on the board. Clicking a line selects it; the first line is selected at the start.
- While stepping, the board only shows positions. Back at the start of the line, the board can be moved again (§6).

### 6. Exploring
- From the analysed position, the player can move pieces for either side. The legal moves come from the server.
- Each move gets a new analysis of the new position.
- **Back to your move** returns to the position after the player's move.

### 7. Leaving
**Next**, **↻ Retry** or switching mode ends the analysis.

### 8. Engine settings
- Stockfish is the pinned binary the batch analysis already uses (`engine.path`).
- One engine process serves the app and handles one analysis at a time. It starts on the first request, not when the app starts.
- Depth **18**, the same depth as the stored scores. Measured 2026-12-22 on the dev machine with 3 lines: 0.4–0.8 s per position.
- Live scores can differ a little from the stored ones. The search state differs, and stored scores come from a two-pass batch. The verdict always uses the stored scores.
- If Stockfish is missing, the panel shows an error naming `scripts/get_stockfish.py`. The rest of the page works as before.

## Open questions (with placeholders)

| Question | Placeholder (configurable where it's a number) |
|---|---|
| How many lines to show | 3 (`live_analysis.lines`) |
| How many moves of each line to show | 10 plies (`live_analysis.max_plies`) |
| A time cap per analysis | 3 s (`live_analysis.max_seconds`); the depth is reached first in all measured positions |
| Which way scores read | The player's view: + is good for the side the player moved for. The panel labels it "(your view)". The same question is open for the find-a-good-move scores (the user's question of 2026-12-21: Lichess shows White's view). |
| An evaluation bar beside the board | None |
| Promotion while exploring | Always a queen, like the game |
| Attempts and stats | Analysing never changes a verdict or a recorded attempt (attempts aren't recorded yet) |
| Layout | The panel goes in the side column under the result. The Analyze button sits in the bar under the board. |
