# Journal
_Newest first. Short entries as work happens: what was done, what was learned, what surprised us._

## 2026-12-23 (colour code: Threats)
- Added the Threats view: attacked pieces only, red for the player's and orange for the opponent's; attackers as solid dots on the top edge and defenders as hollow rings on the bottom, in piece colours, weakest first. Batteries count: from the square outwards, a piece attacking along the line counts, and so do the line pieces of its side lined up behind it.
- Checked against a python-chess reference that peels attackers off the board until no new one appears (an exchange in miniature): 16,676 (piece, side) counts on 404 positions, four hand-made batteries included, 0 mismatches. Bank position 137 shows a pawn-and-queen battery on h5 and a hanging pawn on e4.

## 2026-12-23 (colour code: Weakest)
- Added a Weakest style to the colour code: a square shows its least valuable attacker's colour (pawn, knight, bishop, rook, queen, king last). In Both, the opponent's rings follow the style. Checked in headless Edge on a square covered by a pawn and a bigger piece.

## 2026-12-23 (colour code)
- Built the colour code switch (specs/colour_code_spec.md): `static/colour_code.js` reads the pieces from chessground, works out each side's attacked squares (pawn captures, knight and king squares, line pieces up to and including the first piece hit), and draws them in an SVG layer between the board and the pieces. Three styles (dots, strongest, split) and three sides (mine, opponent's, both with the opponent as rings); remembered in the browser.
- Checked the attack logic in headless Edge against python-chess `board.attacks` on 401 bank positions, both sides: 0 mismatches. CI can't test the JavaScript (no browser there), so this check ran locally.
- The user's colours (red, purple, blue, green, yellow, plus orange for the king) failed the dataviz checker when every pair must stay apart: blue vs purple and red vs green for colour-blind vision, orange vs yellow for everyone. Four hand-tuned sets failed; a scripted search over OKLCH lightness and chroma, keeping the hues, passed every pair in one run. The passing shades differ in brightness, so dots get a dark outline and a fixed place per piece type.
- Dots under the pieces hid behind piece bases, so dots are drawn over the pieces at the square edges; fills and rings stay under. Docker Desktop wasn't running at the start (database connections timed out rather than failing); started it like the launcher does.

## 2026-12-23 (hide the mate-in number)
- Added a "Show the mate-in number" checkbox under the levels in checkmate mode. Off, the prompt says "find the checkmate", a correct move says "Keep going." instead of "Mate in N more", and once the puzzle ends the prompt and result say "It was a mate in N". Each text is rendered with and without N, and a class on the page body picks one, so ticking the box mid-puzzle switches at once. Remembered in the browser (localStorage), on by default.
- Checked in headless Edge: the box on and off, a correct first move in a mate in 3 (the solution read from the database), switching mid-puzzle, a wrong move revealing N, and the setting surviving a reload.
- If only one level is ticked, the number can still be inferred; the toggle hides the label only.

## 2026-12-23 (rules v1.9 sync)
- Synced the project-format-toolkit rules from v1.7 to v1.9: repo visibility (recorded as public) and cross-project lessons. Copied `scripts/check_pr_body.py`; by hand, added its CI step after the STATUS.md step, the Lessons section to the PR template, the `skip-lessons` label, and the two `~/.claude/lessons/**` permissions in `.claude/settings.json`.
- The lessons index already holds the seven lessons from this project's last two sessions (PowerShell stderr, IPv6 localhost, no-cache, the shutdown header, the launcher pattern, Playwright with Edge, a stopped Postgres container hanging), and the plugin hook showed it at this session's start.

## 2026-12-22 (engine analysis)
- Built the Analyze button (specs/analysis_spec.md): Stockfish runs live in the app, only after the move is judged and only on request. One engine process starts on the first request; a lock runs one analysis at a time. Depth 18 with 3 lines took 0.4-0.8 s in four test positions (1-4 threads made little difference; 2 kept).
- Checked in headless Edge in both modes: the button is hidden before the move, a wrong mate move gets three lines from the player's view, stepping highlights the move and shows the position, Start position analyses the puzzle's first position (the stored mate was found), exploring a move re-analyses, Back returns, and Retry ends it. Screenshots at desktop and phone widths.
- In one sharp middlegame the 3 s cap stopped the search at depth 14; the panel shows the depth reached. If that happens often, raise `live_analysis.max_seconds`.
- After your move, the lines are ordered by the opponent's best defence, since it's their turn. So "+7.82" can come before "mate in 11": the mate needs the opponent to defend badly.

## 2026-12-22 (close app button)
- Added a "Close app" button at the right of the tab bar on both pages. After a confirm, the page calls `POST /api/shutdown`; the app runs `docker compose stop` (the data volume stays), replies, then exits. The launcher waits on the app's process, so its window closes by itself. The page then says the app is closed, since a page can't close a tab it didn't open.
- Checked for real: the app started the way the launcher starts it, the button clicked in headless Edge, the launcher's process exited with 0, the app stopped answering and the container showed "Exited (0)". Screenshots at desktop and phone widths.
- The database container was found stopped twice today with Docker Desktop still running. The test suite then hangs instead of failing, because connecting to Postgres waits rather than being refused. Starting it (`docker compose up -d --wait`) fixed both times; the shortcut does that on every start.
- The user's Retry problem was Chrome (the default browser, opened by the shortcut) holding the old script from before the no-cache fix; a fresh browser worked. One Ctrl+F5 or clearing Chrome's cached files fixes it once.

## 2026-12-21 (no stale page files)
- The user's Retry button never turned on, even after a refresh. The running app served the new script; the browser had kept its stored copy of the old `app.js`. The app sent no `Cache-Control`, so Edge guessed how long the copy stayed good (a share of the time since it last changed), and a plain refresh revalidates only the page itself. The new page's button starts disabled and the old script never enables it.
- Fix: every response outside `/api/` carries `Cache-Control: no-cache`, so the browser asks each time and gets a 304 when nothing changed.
- First browser test in this project: Playwright driving the Edge already installed on Windows (`channel="msedge"`, no browser download), run from a scratch folder. It played a wrong mate-in-1 move, pressed Retry and moved again. Worth reusing for the other "not tried in a browser" items.

## 2026-12-21 (retry button)
- Added a ↻ Retry button next to Next, under the board, in both modes. It puts the current checkmate puzzle back at its first move, or the current position back before the move, with the result and arrows cleared. It reuses the puzzle the page already holds, so there's no new fetch, and it cancels a pending Auto-next. It's greyed out until the first move.
- A counter (`boardToken`) goes up on every reset, so a server reply that arrives after a retry is dropped and can't paint over the reset board. The same check covers the 350 ms delay before the defender's reply is shown.
- Checked by tests (the button is under the board, shows the symbol, has the accessible name "Retry" and starts disabled), tree-sitter (no syntax errors) and the element ids. Not tried in a browser yet.

## 2026-12-21 (desktop launcher)
- Added `scripts/run_app.ps1` and a "Chess Training" desktop shortcut that runs it: it starts Docker Desktop if needed, the database (`docker compose up -d --wait`), then the app, and opens the browser. If the app already answers, it only opens the browser (0.8 s). From cold, the app answered in about 14 s.
- Two Windows PowerShell 5.1 traps found while testing: with `$ErrorActionPreference = "Stop"`, a native command's stderr (`docker info` when Docker is down, `docker compose` progress) becomes a terminating error, so those run through `cmd /c`. And `Invoke-WebRequest http://localhost:8000` timed out because `localhost` resolved to IPv6 first while uvicorn listens on 127.0.0.1 only; the checks use 127.0.0.1.
- The shortcut lives on the desktop, outside the repo. Recreate it by pointing a shortcut at `powershell.exe -NoProfile -File <repo>\scripts\run_app.ps1`.

## 2026-12-18 (reports: the tab)
- Built the Reports tab: `/reports`, with source, colour, piece and view filters, and a line chart, a heatmap table and 100% stacked bars (Chart.js 4.4.1 from a CDN). Counting the 100,000 games takes 1.4 s the first time and is cached after (3 ms).
- Real games vs book lines: White's first move is a pawn 96% of the time in both, but Black's first move is a pawn in 90% of real games and only 77% of book lines (book theory over-represents 1...Nf6 lines). By move 5 real games are close to even between the sides: pawn 38%, knight 25–27%, bishop 24%.
- Still no browser here, so the charts weren't looked at: tests, both endpoints on real data, the CDN link, tree-sitter (no syntax errors) and the element ids were checked. Node isn't installed, so the dataviz palette validator couldn't run; the charts use the palette's dark steps on the dark surface they were validated for (#191919) instead of the page's #262421.

## 2026-12-18 (reports: the games sample)
- `scripts/get_games.py` streams the November 2026 Lichess games file and stops after 100,000 games: 9–10 s here (the earlier 4 s test only counted games, without parsing). Saved as Parquet, 4.3 MB. The checksum of the games' text was the same on every run, so it pins the sample.
- Lichess move text carries `{ [%clk …] }` and sometimes `[%eval …]` comments and `?!` marks; they are stripped before the SAN is kept. 3,827 games end before move 20 (a few have no moves at all), so later move numbers rest on slightly fewer games.
- This sample's speeds (blitz 45%, bullet 36%, rapid 17%) differ a little from the first test's Event counts, which kept tournament games apart.

## 2026-12-18 (HTTPS certificate fix)
- Testing a stream of the Lichess games file for the planned report failed: Python rejected database.lichess.org's chain ("certificate has expired") while curl was fine. The leaf certificate is valid (2026-11-07 to 2027-02-05, Let's Encrypt YE2); Python's default store didn't chain it. GitHub still verified. `scripts/get_puzzles.py` would have failed the same way on its next download.
- Fix: all downloads go through `chess_training/download.open_url`, which verifies against certifi. Checked live against all four download URLs (1 KB each).
- Measured for the report plan: the first 100,000 games of the November 2026 games file (30.9 GB in total) stream in about 4 s, downloading 33 MB.

## 2026-12-18 (checkmate auto-next, Next button under the board)
- Added an Auto-next checkbox (checkmate mode): 1.5 s after a solve the next puzzle loads; a wrong move waits for "Next puzzle". Switching mode, pressing Next or unticking the box cancels a pending auto-next, and it only fires if the same puzzle is still showing.
- Moved the Next button under the board. While checking the phone layout found the page already scrolled sideways on a 375 px screen: the board is 90vw wide and the page had 2 rem padding each side. Phones now get 0.75 rem.
- Still no browser here: checked by tests, tree-sitter (no syntax errors) and that every element id the script uses exists.

## 2026-12-18 (checkmate mode, part 3: the mode)
- A forked agent built the mode (mate.py, three /api/mate endpoints, the page toggle) in its own git worktree while parts 1 and 2 were built and merged. Rebasing it onto main: the migration commit dropped out (already squashed in #37), and the two `mate_mode:` config blocks were merged by hand.
- The guard only allows the env file in the current folder, so the fork couldn't point at the main checkout's one and tested against a throwaway Postgres container. Re-run from the main checkout against the real bank: 261 passed.
- Checked over HTTP with real data: one puzzle per level played to mate (e.g. a 5+ puzzle, 34. Nd7+ … 38. Rxg8#), a wrong first move fails and returns the solution, levels "1,5" serve only 1 and 5+, and 300 find-a-good-move draws hit no checkmate-only position. No browser tool here, so the page wasn't clicked through. `app.js` parses cleanly with tree-sitter; esprima can't read `catch {` (ES2019), on main's copy too.
- The guard also blocks any command whose text names the env file, even in prose (a PR body, a journal entry). Write around it.

## 2026-12-18 (checkmate mode, part 2: importing new mate puzzles)
- Imported 25,785 new mate puzzles in 50 s (5,000 each for 1–4, all 5,785 of 5+); none failed the line checks. They sit on 25,746 new positions: 39 puzzles share a board with another new one, and none matched a board already in the bank. The bank now has 38,463 positions.
- Checked on the real data that they stay out of the main game: the analysis queue is 0, the game serves 12,715 positions, and the progress line still reads "All 12,715 positions done".
- The first version of the main-game rule broke two analysis tests whose positions have no source rows. Narrowed the rule to "has a mate_puzzle source and no main-game source", so nothing else changes.

## 2026-12-18 (checkmate mode, part 1: solution lines)
- Migration 0005 adds `puzzle_solution` and `mate_in` to `position_sources`. The backfill reads the 300 MB dump in about 20 s and filled all 1,848 bank mate puzzles: every Lichess line was legal, ended in mate and matched its tag. The 42 mates of 5+ are 5: 32, 6: 7, 8: 1, 9: 2.
- PR 3 (the mode itself) is being built in parallel by a forked agent in its own git worktree under `.claude/worktrees/`. That folder isn't gitignored, and ruff scans it, so stage by file name and lint with `--exclude .claude`.

## 2026-12-18 (checkmate mode spec)
- The user asked for a mate-in-N mode. Measured the supply first: after the quality filter the Lichess dump has 621,495 / 590,400 / 158,100 / 25,212 mates in 1–4, and 5,827 of 5+ (5: 4,434, 6: 1,001, 7: 308, 8: 65, 9: 15, 10: 4). Lichess's `mateIn5` tag means 5 or more.
- The bank stores no puzzle solution lines, so even its 1,849 Stockfish mate positions can't be played move by move without a migration.
- Docker hit `ERROR_NO_SYSTEM_RESOURCES` again after 14 days of uptime. No other WSL distro was running, and 6 GB of RAM and 12 GB of commit were free, so memory wasn't short. The user rebooted before a `wsl --shutdown` retry finished, and the reboot fixed it. `.wslconfig` is still 3 GB.
- Imported `specs/mate_mode_spec.md` (ready, 20:06) from the inbox. The dev tab drafted it at 20:00 from the user's answers; the design chat revised it.

## 2026-12-18 (rules synced to v1.7)
- Synced the project-format-toolkit rules from v1.2 to v1.7: `.claude/universal-rules.md` and the guard and session-start hooks. The new rule (every PR updates STATUS.md) needed its CI step added to `.github/workflows/ci.yml` by hand, since ci.yml isn't a synced file.
- The branch-name guard rejects dots, so `chore/sync-rules-v1.7` had to be `chore/sync-rules-v1-7`.

## 2026-11-16 (win-% with one decimal)
- At L = 5, a move 5.24 below the best read "lost 5 win-%", which looked like it was inside the cap. Verdicts and the red 2nd-best label now show one decimal (#33), e.g. #4671 h4 reads "lost 5.2 win-%".
- The move acceptance spec's examples still use whole numbers; it's noted in the spec log for the design chat to update.

## 2026-11-16 (design decisions built: G = L = 5, buckets, no claim)
- The first round trip through the design tab: 3 specs came back in the inbox at 12:45, each based on main's copy. They were imported in #27, and the workflow was recorded in #28.
- #29 put G = L = 5 and the four buckets in `config.yaml`. The tuning report then reproduced the spec's figures exactly (openings 14% only-move, median 6). An analysis config test had assumed L = 6 (deep_margin 11 < 2 × L); with L = 5 the minimum is 10.
- Four buckets needed no code: `ScoringSettings.difficulty()` was already written for any number of boundaries.
- Removed the "only good move" checkbox from the page, the API and the scoring figures. Its column goes in a separate `data:` PR (migration 0004), so the code first stops using it, then the schema drops it.
- `gh pr checks --watch` right after a push can report "no checks" before CI registers the run. Branch protection then refused the merge, correctly. Wait a few seconds before watching.

## 2026-11-16 (the game reads from the bank)
- Docker failed again with `ERROR_NO_SYSTEM_RESOURCES`, although `.wslconfig` (3 GB) was still in place, 10 GB of commit was free and no `vmmem` was stuck. `wsl --shutdown`, then starting Docker Desktop again, fixed it without a reboot. The PC had been up for a week.
- The full analysis had already finished on 2026-11-11 (11:54–16:33): 12,715 positions and 399,797 scored moves. STATUS.md still said 172 because it was saved before the run.
- Full-bank tuning report (G = 5, L = 6): openings are 14% only-move with a median of 8 acceptable moves and 35% close misses. Puzzles are 99% only-move and all their misses are blunders. 1,849 positions have a forced mate as the best move. It goes to the design chat, which now runs in a second Claude Code tab: it reads specs from main and writes only to `../chess_design_inbox/`, a folder next to the repo.
- Built step 6, part 1: the game serves bank positions and shows the §8 display. Checked live: Fool's Mate (#51) gives "Qh4#: Acceptable (1st of 1)" with "h5: misses the mate" in red. The Sea-Cadet position (#4781) has 2 acceptable moves, Nd5# and Bg5+ (mate in 2).
- Move acceptance's caching question, measured as the spec asks: loading a position's stored scores and building its acceptable set takes 0.69 ms per move (median over 300 random bank positions; p95 0.97 ms, max 2.6 ms). That's no reason for a cached column, so the placeholder "compute when needed" holds; the question stays open for the design chat. Picking a random position lists all 12,715 playable ids, about 90 ms per "Next position", because no index leads with `engine_version`. Fine locally, but worth caching or indexing before hosting.
- Review fixes (pr-reviewer): only connection errors (OperationalError, InterfaceError) answer 503; other database errors stay 500s, so a bug in part 2's writes won't look like an outage. The page copes with error replies that aren't JSON.
- Tests: `/api/stats`'s direct-call test now passes the rolled-back connection in, because the endpoint takes it as a dependency.
- This Git Bash has no bare `python`. Run scripts with `uv run python`.

## 2026-11-11 (attempts table and scoring)
- Migration 0003 adds `attempts` (#24). An attempted position can't be deleted (RESTRICT), which protects the player's history.
- Built scoring §1–§7 (`chess_training/scoring.py`, #25): recording, the figures, the five breakdowns, the claim figures and recomputing, plus a CLI report and `/api/stats`. 16 tests on synthetic positions.
- Nothing writes real attempts yet: today's game plays 4 hardcoded positions that aren't in the bank. Recording starts with step 6.

## 2026-11-11 (move acceptance)
- Built the acceptable-set rule, the verdict and the tuning report while the analysis runs. They read stored scores only. Nothing touched `analysis.py` or the engine config, so a replacement worker can't load changed code.
- First report (4,604 positions): **puzzles are 99% only-move positions** and their wrong moves are all blunders. **Openings are 15% only-move**, with a median of 8 acceptable moves and a third close misses. G and L only really matter for openings, so the report gained an openings-only G × L grid. There, L drives the set size (5 / 8 / 11) and G drives the only-move share (23% → about 10%).
- The report runs in about 9 s on 4,600 positions.
- Review follow-up: a non-mating move in a mate position read "lost 0 win-%" and counted as a close miss. Its verdict now says "misses the mate", and the user decided that a missed mate is always a blunder (`miss_kind()`, scoring §6).

## 2026-11-11 (design chat round: move acceptance, challenge mode, scoring)
- The design chat sent updated move_acceptance and challenge_mode specs (forced mates, the pass rule, what the player sees after a move), merged in #20, and a new scoring spec: accuracy %, no points.
- Mistake, twice:
  - The commit for #20 used `git add -A`, which swept in the design chat's brand-new `scoring_spec.md` (13:27 draft), unreviewed and unlogged.
  - Then the 13:29 copy was reviewed, but the design chat overwrote it with 13:46 (status ready, §4–§7 added) before the commit. So #21's first records described a version that was never in git. The pr-reviewer caught it, and #21 now matches 13:46.
  - Lessons: stage spec imports by file name, never with `git add -A`. Just before committing, check each staged spec's `Last revised` against the one reviewed (`git show :specs/<file> | head -3`).
- Checked the scoring spec against the bank: there are 149 opening families over 7,717 named positions (about 50 each), so that breakdown isn't too thin. The 5,000 puzzle positions have no opening name and appear only in the other breakdowns. Attempts aren't stored yet, so building this spec needs a migration.

## 2026-11-11 (stop and resume the analysis)
- The user wants to run the 4–5 hour analysis in short sessions. It was already resumable, but Ctrl+C with 10 worker processes on Windows could leave a mess (tracebacks, a hang, orphaned Stockfish processes).
- Now: workers ignore Ctrl+C, Stockfish runs in its own process group, and the main process catches Ctrl+C (and Ctrl+Break), terminates the pool and prints "Stopped. … X of 12,715 done. Run the same command again to continue."
- Tested on this machine with a real Ctrl+Break after 25 s: it exited in 5 s with code 0, no stockfish.exe was left, the 17 positions finished were saved, and a restart carried on (167 → 172).
- The time estimate from a short session runs high (6.9 h from a 30 s session), because it includes starting 10 engines.

## 2026-11-11 (batch analysis)
- Built position pipeline step 5: `chess_training/analysis.py` (two-pass Stockfish scoring, 10 parallel workers, resumable) and `chess_training/winpct.py`.
- Timing on the first 100 positions: 98 s wall time. 50 more took 56 s. The review pointed out that the simple estimate (3.4 h) ignored the bank's mix: 61% openings, against 55% in the sample. Weighted by what is left, it's about 4–5 hours. Opening positions average 13.5 s, because about 14 of their 32 moves stay within 15 win-% of the best and get the depth-18 pass. Puzzles average 1–3 s, with about 2 moves sent deep.
- Spot check: after 1.e4 e5 2.f4 d5 (Falkbeer), the stored best moves are exd5 −0.19 and Nf3 −0.21, both at depth 18.
- The 150 analysed positions stay in the bank. The full run skips them.
- Two bank positions have no legal moves: the mates that end "Fool's Mate" and "Sea-Cadet Mate". Analysis now skips and reports them. Before the fix they would have stayed pending forever. Step 6 must not serve them.
- Review fixes before the long run: store the depth Stockfish actually reached, log a failed position and carry on, weight the estimate by the remaining mix, and test that a fresh engine gives the same scores as a used one.

## 2026-11-11 (endgame rule without queens)
- The user settled both open questions from the puzzle importer: the unplaced tags are not themes (#14), and endgames now allow 3 pieces for a side without a queen, checked per side.
- Added `relabel_phases`, because the importers only label boards they add for the first time. It changed 298 positions (all middlegame → endgame), and a second run changed none.
- The remaining 702 disagreements with Lichess are queen positions (Q+R+R v Q+R+R, Q+R+B v Q+R+N, and so on). That's deliberate.

## 2026-11-11 (puzzle importer)
- Built position pipeline step 4: `chess_training/puzzles.py` and `scripts/get_puzzles.py`. It streams the 310 MB zstd dump (new dependency: `zstandard`; Python 3.13 has no built-in zstd), filters it to 4.48M puzzles, samples 5,000 and upserts them. The whole run takes about 45 seconds, and a second run adds nothing.
- None of the 5,000 sampled boards were already in the bank from openings.
- The 3200–3399 band has only 14 puzzles in the whole dump. Its share went to the other bands, as designed.
- The phase check found a real gap: Lichess calls about 1,000 sampled puzzles endgames that our rule calls middlegame. Most have 3 pieces against 3 or 2. Sent to the design chat. The rule is unchanged.
- The rollback in this PR is the safe two-step version: delete the puzzle source rows, then only the positions left with no source.

## 2026-11-11 (puzzle opening tags column)
- Planning the puzzle importer found that spec §5 asks to store `OpeningTags` but §2 has no column for them. Migration 0002 adds `position_sources.puzzle_opening_tags` (nullable, so no backfill).
- Also settled while planning (they go in with the importer PR): the 11 theme tags the spec doesn't place are not themes for now (placeholder, sent to the design chat), and the rating bands are filled so that final totals are even.

## 2026-11-11 (opening importer)
- Built position pipeline step 3: `chess_training/openings.py` (pure build step + idempotent upsert), `scripts/get_openings.py` (pinned commit, checksum-verified), and `chess_training/fen.py` (`fen_key`, which the puzzle importer will reuse). It imports 7,717 positions and 8,499 source rows in about 8 seconds. 125 positions have more than one name, and none are unnamed. All are labelled opening (no endgames by move 10).
- The user settled the ECO question: exact match line, otherwise nearest ancestor.
- The schema tests used the position after 1.e4, which now exists in a filled bank. They switched to a bare-kings position no importer produces. The DB fixtures moved into conftest.py so other tests can share them.

## 2026-11-09 (phase labeller)
- Built position pipeline step 2: `label_phase()` in `chess_training/phase.py`, with its numbers in the `phase:` section of `config.yaml` and 16 tests.
- Planning found three gaps in spec §3: opening vs endgame overlap, queen endings and double-rook endings. The user settled all three: endgame wins, plus a limit of 2 pieces per side.
- Learned: with a piece limit of 2, the 8-point test is redundant (three pieces are at least 9 points). Kept it so the config stays flexible.
- The user asked that questions restate any shorthand (like "step 2"), since it isn't obvious without scrolling back. Saved as a standing preference.

## 2026-11-09 (position bank tables)
- Built position pipeline step 1: migration 0001 with `positions`, `position_sources` and `position_moves`, table definitions in `chess_training/db.py`, and 14 schema tests that run inside rolled-back transactions, so local data is never touched. CI now also runs `alembic check` and a downgrade/upgrade round trip.
- Docker Desktop wouldn't start (`ERROR_NO_SYSTEM_RESOURCES`): committed memory was 24 of 29 GB, and WSL2 tries to reserve half the RAM (about 8 GB). A stuck `vmmem` process survived `wsl --shutdown --force`. Fixed with `~/.wslconfig` (memory=3GB, swap=1GB) and a reboot.
- gitleaks flagged a FEN stored in a variable named `START_KEY` as an API key (a false positive triggered by the word "KEY"). Renamed the variable rather than allow-listing it.
- Spotted a spec conflict: the opening `source_ref` (the line's PGN) would break the unique rule on (`source`, `source_ref`). The user chose to use the moves played so far.

## 2026-11-09 (spec timestamps)
- The user added a `Last revised` timestamp to all three specs. Added rules to CLAUDE.md for keeping it current and for comparing an incoming spec against the repo copy. The spec log overview now shows the full timestamp.
- move_acceptance_spec's timestamp (2026-11-06T18:43-08:00) is the time of its last content change, not today. Timestamps record when the content last changed, not when it was imported.

## 2026-11-09 (specs back from the design chat)
- The user brought back updated position pipeline and challenge mode specs. The pipeline spec is now ready, with all its open questions settled, so development can start with the step 1 migration whenever the user says go.
- Added `specs/spec_log.md` at the user's request, recording when each spec was created, updated and built.
- The branch-name guard hook reads everything after the new-branch flag up to the end of the command, so a branch-creation command chained with a semicolon gets blocked. Run branch creation as its own command.

## 2026-11-06 (specs and design workflow)
- Set up a design workflow: the user discusses design in a Claude Desktop chat and drops the resulting specs into `specs/`. Added the challenge mode spec (from the user), plus position pipeline and move acceptance specs (drafts).
- The user proposed replacing "top 3" with a statistical "acceptable moves" rule. Refined it into a gap-based cut on win % with a cap. Standard deviation collapses when many moves tie and lets slow chains drift, and win % makes a pawn matter less when the game is already decided.
- Learned: checking the numbers mattered. I had quoted +0.2 as 53.7% win (it's 51.8%), and a cap of L=10 would accept a −0.85 move when the best is +0.2. L=6 fits the user's own "+1.0 → +0.2 is a real loss" (7.3 points).
- Learned: the Lichess puzzle database (about 5M) is far too big to score every move of every puzzle, so puzzles will be sampled.
- Produced a prioritized list of open questions for the design chat (P1 blocks development).

## 2026-11-06 (game loop skeleton)
- Built the first playable version: FastAPI + python-chess + Stockfish 19, and a chessground board page. Shows a sample position, takes the player's move and the "only good move" checkbox, then shows the top 3 moves as arrows, the move's score and the pawns lost.
- Stockfish 19 ships "universal" builds per OS that pick CPU features themselves, so the download script needs no CPU detection. Our SHA-256 checksums matched GitHub's published digests.
- Depth 18 takes about a second per position on this machine. Sample check: Caro-Kann Advance top 3 within 0.16 (several fine moves); Blackburne Shilling trap Qxg2 +7.2 vs about −5 for anything else (a clear only move).
- FastAPI's TestClient warns that `httpx` is deprecated in favour of `httpx2`; harmless for now.
- Tests skip without Stockfish locally but fail in CI (CI=true), so a broken download step can't hide behind skipped tests.

## 2026-11-06 (position sources)
- Decided the position sources: generated named-opening lines (up to move 10, both sides), plus Lichess puzzles and quiet positions from real Lichess games.
- Learned: Lichess puzzles already carry phase and opening-name tags, but their opening puzzles are tactics, not theory. Most named opening lines end before move 10.
- Agreed on one phase rule for all sources (opening by move number or theory, endgame by material).

## 2026-11-06 (later)
- After a restart, Docker Desktop was running; Postgres 16 came up healthy, and Alembic connected (no migrations yet).
- Created the public repo, pushed the scaffold commit; the first CI run passed (lint, gitleaks, migrations on a fresh DB, tests).
- Turned on the gates: pre-commit + commit-msg hooks, squash-only merges with branch auto-delete, and main protection requiring the `checks` job (admins included, no force-pushes).

## 2026-11-06
- Scaffolded the project with project-format-toolkit v1.2.0 (app, Postgres, PR template C).
- Captured the initial game concept in README: top-3 engine moves, the "only good move" checkbox, and scoring non-top-3 moves that don't make the eval meaningfully worse.
- Alembic's patched `migrations/env.py` had a comment over ruff's 100-char limit; wrapped it.
- Docker Desktop was installed but not running, so `docker compose up` failed; the user is restarting the machine before the Postgres step.
- The guard hook blocks any shell command that mentions `.env`, including `git check-ignore`.
