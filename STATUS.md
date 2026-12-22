# Status
_Last saved: 2026-12-22 14:10 · Overwritten in every PR, and by /project-format-toolkit:save-state when something changed since the last PR._

## Where things stand
- **Run it:** double-click the "Chess Training" shortcut on the desktop (or `powershell -NoProfile -File scripts\run_app.ps1`). It starts Docker Desktop if needed, the database and the app, then opens http://localhost:8000. To stop, press **Close app** (right of the tab bar): it stops the app and the database container and closes the launcher's window. Closing the window instead stops only the app.
- Two tabs: **Play** (`/`) and **Reports** (`/reports`). Reports has one report so far, which piece type moves at each move number (1–10 per side), from 100,000 real Lichess games or the bank's book lines, with source, colour and piece filters and three views (line chart, heatmap table, 100% stacked bars).
- The Play page has two modes, toggled at the top. **Checkmate** (specs/mate_mode_spec.md): mate-in-N puzzles from the selected levels (1, 2, 3, 4, 5+), judged by the Lichess rule, with the defender's replies from the stored solution; a wrong move ends the puzzle and shows the solution. An **Auto-next** checkbox loads the next puzzle 1.5 s after a solve (never after a mistake). The Next button sits under the board, with a ↻ Retry button beside it (both modes) that puts the current puzzle or position back at its start; greyed out until the first move. **Find a good move**: the game plays from the position bank: `uv run --env-file .env uvicorn chess_training.app:app --reload`, then open http://localhost:8000 (`?id=<n>` for one position). A random bank position; after the move: the verdict, the count of acceptable moves, arrows for up to 3 of them, a "show all" toggle, and the 2nd-best move in red in only-move positions (move acceptance §8). No engine runs while playing, and there is no "only good move" checkbox. Win-% losses show one decimal ("lost 5.2 win-%"). Attempts aren't recorded yet.
- Real games for reports: the first 100,000 rated games of the November 2026 Lichess file, first 20 moves each, in `data/raw/games/` (Parquet, not in git; `scripts/get_games.py`, pinned in `config.yaml games:`).
- Pages, scripts and styles are sent with `Cache-Control: no-cache`, so a plain refresh after an update always gets the new files.
- Downloads (puzzles, openings, Stockfish, games) verify HTTPS certificates against certifi (`chess_training/download.py`); Python's default store had stopped trusting the Lichess server's new chain.
- Stack: FastAPI + python-chess, Postgres 16 in Docker, Stockfish 19 (pinned, `scripts/get_stockfish.py`) used only by the batch analysis, chessground 9.2.1 from a CDN. License GPL-3.0-or-later.
- Position bank: 7,717 opening and 5,000 puzzle positions, plus 25,746 checkmate-mode-only positions (25,785 mate puzzles, never analysed or served in the main game; `pools.in_main_game()`). The full analysis finished on 2026-11-11: every position with legal moves (12,715) is scored. The 2 checkmate boards are never served.
- Specs in `specs/`: engine analysis after a move (`analysis_spec.md`) = **ready** (being built next); reports (`reports_spec.md`, piece type by move number) = **in progress** (everything under Decided built; open questions on placeholders); challenge mode = **ready**; checkmate mode (`mate_mode_spec.md`, mate in 1/2/3/4/5+) = **in progress** (everything under Decided built: solution lines, 25,785 new checkmate-only puzzles, the mode in the API and page; open questions on placeholders); position pipeline = **in progress** (step 6 part 1 of 3 built); move acceptance = **in progress** (everything built; G = L = 5 decided and in `config.yaml`); scoring = **in progress** (built, with blunder_line 15 and four difficulty buckets; the "only good move" claim removed, its column dropped by migration 0004; recording real moves and the Stats page are step 6 parts 2 and 3). `specs/spec_log.md` has the history.
- Rules: universal-rules v1.7 (synced 2026-12-18). Every PR updates STATUS.md, and CI fails a PR that doesn't unless it has the `skip-status` label.
- Design runs in a second Claude Code tab. It reads specs from main and writes new or updated specs only to `../chess_design_inbox/` (a folder next to the repo, outside it). The dev tab imports them by file name on a `docs/` branch. The full-bank tuning report is there: `acceptance_report_2026-11-16.txt`.

## Unfinished work
- None.

## Next steps
1. Play-test in a browser, including a phone-width window: checkmate mode with Auto-next and Retry, and the find-a-good-move game (its page script was restructured into two modes). Retry in checkmate mode was checked in headless Edge (Playwright, `channel="msedge"`); the rest over HTTP and by tests only.
2. Step 6 part 2: record each move in `attempts` (`scoring.record_attempt`). Count only the first try at a puzzle, so Retry can't raise accuracy.
3. Step 6 part 3: the Stats page (layout placeholder: overall, then one table per breakdown, all-time and recent).
4. Look at the Reports tab in a browser (not done: no browser here). On a new machine, fetch the games first: `uv run python scripts/get_games.py` (~10 s).
5. Ask the design chat to fold Auto-next and Retry (built on the user's requests) into mate_mode_spec.
6. When the design chat sends specs back (it is working on choosing the next position): import them from the inbox on a `docs/` branch.

## Open questions
In the design chat (agenda in priority order):
- ~~P2~~ settled in the design chat on 2026-11-16: G (Max Single Drop) = L (Max Below Best) = 5 (move acceptance §9). Still open there: renaming the config keys (placeholder: keep `G` and `L`, names as comments) and caching the set size (placeholder: compute when needed; measured 0.69 ms per move).
- **P3** (scoring_spec): the data-dependent parts were settled on 2026-11-16: `blunder_line` = 15, difficulty buckets 1 / 2–4 / 5–9 / 10+, and the "only good move" claim removed. Small choices with placeholders: opening click-through, combined breakdowns, recomputing old attempts, the Stats page layout.
- **P4, built with placeholders now:** choosing the next position (uniform random), what the page shows before a move (phase and opening name only), promotion (always a queen).
- **Checkmate mode** (mate_mode_spec), built with placeholders: import sizes (5,000 new per level 1–4, all of 5+), choosing the next puzzle, default levels, after a wrong move, what the page shows, promotion, recording attempts, toggle layout, serving new puzzles in the main game later.
- **P4, later:** defining quiet positions, showing how a position arose, feedback after a bad move, difficulty matching, challenge-mode leftovers, accounts and stats, re-analysing after engine upgrades, extending openings, hosting.
