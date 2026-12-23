# Decisions
_Newest first. One entry per decision: what was asked, what we chose, why. Never edit old entries. Add a new one that supersedes them._

## 2026-12-23: A Threats view in the colour code, counting batteries
Asked: The user asked for a "threat mode" that colours only occupied squares, red if the player's piece is threatened and orange if the player attacks an opponent piece, with dots counting the attackers, to do the exchange maths at a glance. Claude pointed out that the maths needs defenders too; the user agreed and asked that batteries count (queen and bishop in line, rook and rook).
Chose (user, after Claude's plan): A fifth style, Threats. Attackers are dots on the top edge and defenders rings on the bottom, both in piece colours, so value shows as well as count. Batteries count in this view only; the other styles keep plain line of sight.
Why: "Attacked three times" means nothing without the defenders, and a pawn attacking a queen matters whatever the count, so piece colours on the dots carry the value. Batteries decide real exchanges (the piece behind joins after the front one trades), so leaving them out would make the counts wrong exactly where they matter.

## 2026-12-23: Colour code gets a Weakest style
Asked: The user wants to choose whether the weakest or the strongest attacker's colour shows on a square, because in some positions a pawn covering a square matters more than the queen covering it.
Chose (user, after Claude's recommendation): A fourth option, Weakest, in the existing style picker, rather than a separate toggle that would only apply to Strongest. Order: pawn, knight, bishop, rook, queen, with the king last. In Both, the opponent's rings follow the style.
Why: One control stays one control, and the choice only matters for single-colour squares. A square covered by a pawn is unsafe for any piece, which is what the Weakest view shows at a glance.

## 2026-12-23: Colour code shades and dot placement
Asked: The user named the piece colours (queen red, rook purple, bishop blue, knight green, pawn yellow); the spec asks for shades that stay distinct for colour-blind players. Where do dots go so pieces don't hide them?
Chose (Claude, flagged in the PR): The named hues, with lightness and chroma found by a scripted search so every pair passes the dataviz checker (queen #961d00, rook #6813a3, bishop #66a3e5, knight #71c17b, pawn #f7e862; king #b6671c, the placeholder orange). Dots go over the pieces at the squares' top and bottom edges, each piece type in a fixed place; fills and rings stay under the pieces.
Why: On a board any two colours can touch, so every pair must be distinguishable, not just neighbours in a list. Hand-picked bright versions of the named hues failed for red-green colour blindness; the passing shades separate by brightness. Under the pieces, dots at the edges hid behind piece bases. The fixed place per type gives a second cue besides colour.

## 2026-12-23: Colour code: a switch for every mode that colours attacked squares (specs/colour_code_spec.md)
Asked: The user asked for a "colour code mode" that colours the squares the player's pieces attack, one colour per piece type, stopping at the first piece hit (line of sight). Claude asked how to show squares hit by several pieces, and whether this is a third mode or a switch.
Chose (user): A switch that works in every mode (option A), with three styles the player can switch between: dots per attacker, the strongest attacker's colour, and an even split of the square among the attackers' colours. Also a choice of whose attacks: mine, the opponent's or both. Claude proposed showing the opponent as rings in Both, and the user agreed to try it. The spec is written in the dev tab.
Why: Colouring is a way of looking at the board, so a switch serves every mode, Analyze included, without a new task to design. Each style answers a different question: dots and split show every attacker, and strongest is the calmest to read. Both may be too busy; it is built so the user can judge it on the board.

## 2026-12-23: Checkmate mode can hide the mate-in number while solving
Asked: The user wants to solve mate puzzles without knowing how many moves the mate takes, as an option, while keeping the level checkboxes (Mate in 1 to 5+).
Chose (user, after Claude's plan): A "Show the mate-in number" checkbox, on by default and remembered in the browser. Off, every text that gives N away is replaced while solving; N is revealed once the puzzle ends (solved or failed).
Why: Knowing N narrows the search, and the user wants that harder mode sometimes, not always. Revealing N at the end keeps the feedback. This settles part of mate_mode_spec's open question "what the page shows before a move", so the design chat should fold it in.

## 2026-12-23: Sync to universal-rules v1.9 (cross-project lessons)
Asked: The user built a cross-project lessons system into the project-format-toolkit plugin (v1.9), so discoveries in one project reach the next, and ran sync-rules here.
Chose (user): Take v1.9 in full: every PR body gets a `## Lessons for other projects` section, checked by CI (`skip-lessons` label to skip); accepted lessons go to `~/.claude/lessons/`, which this project's settings now let Claude write without a prompt (the user approved the two permissions). CLAUDE.md records `Repo visibility: public`, read from GitHub.
Why: Capture sits at the PR step, where this project's work actually ends, rather than in /save-state, which is rarely used now. The CI check makes sure the question is asked on every PR; the five tests in universal-rules §4 decide what counts.

## 2026-12-22: Analysis scores read from the player's side
Asked: The live analysis needs a sign convention for its scores (analysis_spec open question "which way scores read").
Chose (Claude, placeholder, flagged in the PR): The player's view, as in the rest of the page: + is good for the side the player moved for, labelled "scores from your view". One function (`live_engine.score_for`) sets it.
Why: The find-a-good-move scores already read this way, and two conventions on one page would confuse more than either one. The user asked on 2026-12-21 whether Black's scores should read the Lichess way (White's view) and chose no action for now; switching both later is one small change.

## 2026-12-22: Live engine analysis after a move, on request (specs/analysis_spec.md)
Asked: The user wants to see how the game goes on after a move, right or wrong, but not for every puzzle: an option to turn the engine on. Until now no engine ran while playing.
Chose (user, after Claude's proposal): An Analyze button after the move is judged, in both modes, running the pinned Stockfish live at depth 18. It shows the best lines after the player's move or from the start, steps through them, and lets the player explore by moving pieces. The spec is written in the dev tab, like the reports spec.
Why: The stored scores have no continuations, so showing "what happens next" needs a live engine, and it costs 0.4–0.8 s per position. Running it only after the move and only on request keeps the puzzle honest. Verdicts still come only from the stored scores, so live results never change a judgement.

## 2026-12-22: A Close app button that stops the database and the app
Asked: The user asked for a "Close app" button that turns off the Docker container, closes the launcher window and shuts down the app.
Chose (user, after Claude's plan): A button in the tab bar on both pages, with a confirm. `POST /api/shutdown` runs `docker compose stop` (stop, not down: the data volume stays), replies, then exits the process; the launcher's window closes because it waits on that process. Docker Desktop keeps running. The endpoint requires a custom `X-Chess-Training: close` header.
Why: Stopping Docker Desktop too would make the next start slow and could affect other projects. Any website open in the browser can send a plain POST to localhost, but adding a custom header needs a CORS preflight, which the app never grants, so only the app's own page can close it. If the stop fails, the app still exits and the page says the database is still running.

## 2026-12-21: Pages and their files are sent with Cache-Control: no-cache
Asked: After an update, a browser refresh kept the old page script, so the new Retry button never turned on. How should the app stop browsers using stale files?
Chose (user, after Claude's recommendation): A middleware adds `Cache-Control: no-cache` to every response outside `/api/` (pages, scripts, styles). Version numbers in the file names (cache busting) were the alternative.
Why: The app runs on localhost, so a check on every load costs almost nothing (a 304 with the ETag), and no build step or file renaming is needed. API responses are left as they are.

## 2026-12-21: A Retry button that resets the current puzzle or position
Asked: The user asked for a retry, shown as a symbol rather than the word, that resets the puzzle after a wrong move.
Chose (user, after Claude's plan): A ↻ button next to Next, in both modes. It goes back to the start of the puzzle (not one move back) and is enabled from the first move on, after a solve too. It keeps the accessible name "Retry" and a "Retry" tooltip. The solution stays shown after a wrong move, so a retry is practice, not a fresh test.
Why: A full reset is the simplest rule and matches "resets the puzzle". When attempts are recorded (step 6 part 2), only the first try at a puzzle should count, so retries can't raise accuracy. This is outside mate_mode_spec, like Auto-next, so the design chat should fold it in.

## 2026-12-18: The piece-by-move report shows shares of all moves, even with pieces hidden
Asked: The reports spec has a piece-type filter and a 100% stacked bar view. When some pieces are hidden, should the remaining shares be re-scaled to add up to 100%?
Chose (Claude, flagged in the PR): No. Every view shows each piece's share of all moves at that move number, so a filter only hides series; the stacked bars then stop short of 100%, and the page says why. Colours are fixed per piece (the dataviz palette's validated slots 1–7, dark steps, on its validated dark surface), so hiding a piece never repaints the others.
Why: Re-scaling would make the same cell read differently depending on what else is ticked ("Knight 27%" becoming 41% with pawns hidden), and the three views would disagree. Hiding is a lens, not a different question.

## 2026-12-18: A Reports tab, starting with which piece moves at each move number
Asked: After a one-off table of piece types per move from the bank's opening lines, the user asked for a Reports tab separate from playing, with this as its first report: interactive, filtered by piece type and colour, with a multi-line chart (y = %, x = move number) and a second view Claude should recommend. Which data, which views, and where is it specified?
Chose (user): Add real games (a streamed sample of the Lichess games file) next to the book lines. Views: the multi-line chart plus both the heatmap table (Claude's recommendation) and 100% stacked bars. 100,000 games, after Claude laid out the precision (about ±0.3 points) and the time (about 4 s). The spec is written in the dev tab (specs/reports_spec.md) rather than the design chat.
Why: Book lines count each named variation once and thin out after move 7, so they describe theory, not play; real games give true frequencies, and counting needs no engine. The heatmap shows exact numbers, the stacked bars each move's mix, and the line chart the trends. 100,000 games is far more precise than the picture needs, and costs seconds.

## 2026-12-18: Downloads verify certificates against certifi's bundle
Asked: Python's default HTTPS check now rejects database.lichess.org ("certificate has expired"), although its certificate is valid until 2027-02-05; it is signed by Let's Encrypt's new YE2 intermediate. How should the download scripts connect?
Chose (Claude, flagged in the PR): One helper, `chess_training/download.open_url`, verifying against certifi's current CA bundle, used by all three download scripts; certifi becomes a direct dependency. `truststore` (the Windows certificate store, as curl uses) also worked and was the alternative.
Why: Verification must stay on. certifi gives the same trusted roots on every machine and in CI, and a future chain change is fixed by upgrading one package. truststore would tie results to each machine's store, which is how this broke.

## 2026-12-18: Auto-next in checkmate mode, and the Next button under the board
Asked: The user asked for an "auto-next puzzle" toggle that moves on unless the player makes a mistake, and for the Next button to sit closer to the board, since on a small screen it needed scrolling.
Chose (user, accepting Claude's proposed defaults): An Auto-next checkbox in checkmate mode only. After a solve the mate stays up for 1.5 s (`mate_mode.auto_next_delay_ms`), then the next puzzle loads; after a wrong move nothing happens until "Next puzzle", so the solution can be read. It starts off on every visit, like the level choices (the spec's placeholder: nothing remembered). The Next button and the checkbox moved into a bar directly under the board, and phones get less page padding.
Why: In find-a-good-move even a correct move shows arrows and the other acceptable moves, which need reading time, so auto-next there would skip the feedback. Under the board, the button is in reach on every screen width: on a phone the side panel stacks below the board, which put the button at the very bottom. The old 2 rem padding also made a 375 px phone scroll sideways (a 337 px board plus 64 px of padding).

## 2026-12-18: Checkmate-only puzzles are kept out of the main game by one rule, checked in two places
Asked: Spec §5 says newly imported mate puzzles get no analysis and are never served in the find-a-good-move game. How is that guaranteed? (The user asked for the guarantee to be spelled out.)
Chose (Claude, flagged in the PR): `pools.in_main_game()` is the single rule: a position is left out when it has a `mate_puzzle` source and no `opening` or `puzzle` source. The batch analysis (`pending`, `terminal_positions`, `progress`) and the game (`playable_ids`, `is_playable`) both apply it, so the game wouldn't serve one even if it had scores. A first version required a main-game source, which also dropped source-less positions (only test rows have none); it was narrowed so nothing but checkmate-only positions changes. The spec's placeholder ("running the analysis would make them playable with no code change") is met by a config switch, `mate_mode.new_puzzles_in_main_game`, rather than by the analysis alone. The import's seeded draw ranks puzzles by a keyed hash of their id, so the sample is the same however the dump is chunked.
Why: Relying only on "no scores, so not served" would let one stray analysis run leak 26k puzzles into the main game. Two independent checks, one rule, and tests on both paths make the guarantee hold.

## 2026-12-18: Mate solution lines live on position_sources, and only mate puzzles get one
Asked: Checkmate mode needs each puzzle's solution line (mate_mode_spec §4). Where should it be stored, and for which puzzles? The spec leaves the schema to Claude Code.
Chose (Claude, flagged in the PR): Two nullable columns on `position_sources` (migration 0005): `puzzle_solution` (UCI moves after the opponent's first move) and `mate_in`, with a check that a mate in N has 2N − 1 moves. Only sources with a mateIn tag are filled. New checkmate-only puzzles get their own source value, `mate_puzzle`. Downgrade refuses to run while `mate_puzzle` rows exist, rather than deleting them.
Why: A solution belongs to a Lichess puzzle, and `position_sources` already has one row per puzzle (unique source + puzzle id), so no new table or join is needed. Storing N lets the check catch a line of the wrong length, and the partial index serves picking puzzles by level. A source value marks checkmate-only puzzles without a new flag column, so "which positions belong to the main game" can be read from the sources (part 2).

## 2026-12-18: Checkmate mode: levels, correct moves, and which puzzles each mode serves
Asked: The user asked for a "mate in N" puzzle mode, separate from the find-a-good-move game, with the player choosing which lengths to practise. How should lengths be grouped, which moves count as correct when the app runs no engine while playing, and which puzzles does each mode serve?
Chose (user, 2026-12-18; written up in specs/mate_mode_spec.md): Five levels, mate in 1, 2, 3, 4 and 5+, multi-select. The Lichess rule: each move must match the puzzle's stored solution, but any checkmating move is accepted, and the defender's replies come from the solution. Puzzles come from the pinned Lichess dump with their solution lines stored. The 1,848 mate puzzles already in the bank play in both modes; newly imported ones play only in checkmate mode and get no Stockfish analysis. Random seeded sampling within a level. The spec was written in the design chat (the user's choice over drafting it in the dev tab).
Why: After the bank's quality filter the dump has 621k / 590k / 158k / 25k mates of 1–4 moves but only 5,827 of 5 or more (nothing past 10), so 5+ is one level, as Lichess groups it. Accepting any move that still mates in time would need Stockfish on every alternative. Keeping new puzzles out of the main game avoids hours of analysis and changes nothing already built.

## 2026-12-18: Adopt universal-rules v1.7 (every PR updates STATUS.md)
Asked: Sync the project-format-toolkit rules from v1.2 to v1.7?
Chose (user ran /project-format-toolkit:sync-rules): Yes. Every PR now overwrites STATUS.md on its branch before it is opened, written as it will read after the merge, and CI fails a PR that doesn't touch STATUS.md unless it carries the `skip-status` label. `/save-state` rewrites STATUS.md only if something changed since the last PR. The CI step was added to this project's own ci.yml by hand, keeping its project-specific steps (Stockfish download, migration check and round trip).
Why: Main's STATUS.md is then current after every merge, instead of only after a save-state, and separate save-state PRs are needed only when nothing else is in progress.

## 2026-11-16: Win-% losses are shown with one decimal
Asked: With L = 5, the h4 move in bank #4671 loses 5.24 win-% and is not acceptable, but its verdict read "Not acceptable (lost 5 win-%)", as if a loss of 5 failed. Show one decimal?
Chose (user): Yes. The verdict reads "Not acceptable (lost 5.2 win-%)", and the 2nd-best label likewise ("Nf3: −12.3 win-%"). Move acceptance §4 and §8 give whole-number examples ("lost 9 win-%", "−12 win-%"); only the precision changes, not the wording.
Why: A whole number hides which side of the cap a move fell on when the loss is close to L.

## 2026-11-16: Drop attempts.claimed_only_move (migration 0004)
Asked: With the "only good move" claim removed (scoring §4), should `attempts.claimed_only_move` be dropped by a migration or left in place unused? The spec left this to Claude Code.
Chose (Claude, flagged in PRs #30 and #31): Drop it, in two steps. First the code stopped reading the column and wrote false (#30), then migration 0004 dropped it (#31). Downgrade re-adds it as NOT NULL with default false.
Why: The table had 0 rows, so dropping lost nothing. An unused NOT NULL column would make every insert keep writing a meaningless value, and readers would wonder what it means. Two PRs keep each one a single change, and main works after each.

## 2026-11-16: The design chat runs in a second Claude Code tab, writing only to an inbox outside the repo
Asked: Can design decisions be made in parallel with development, in two Claude Code chat windows in VS Code?
Chose (user): Two Claude Code tabs in the same VS Code window, replacing the Claude Desktop design chat of 2026-11-06. Both tabs share one folder and one git checkout, so:
- **The design tab changes nothing in the repo.** It runs no git command that changes state, and no migrations, importers or analysis. It may run read-only SELECTs and the tuning report, and it never reads `.env`.
- **It reads specs as they are on main** (`git show main:specs/<file>`), because the working folder may be on a dev branch with unmerged spec edits.
- **It writes specs only to `../chess_design_inbox/`,** a folder next to the repo, using the spec's file name and a fresh `Last revised` at save time. It starts each edit from main's copy.
- **Handoff goes through the user.** The dev tab imports a spec by file name on its own `docs/` branch from main. It checks each staged spec's `Last revised` against the inbox copy, logs the import, merges, then rebases any feature branch onto main.
- The prompt that starts the design tab spells out these rules, its agenda, and the spec format.
Why: Two tabs on one checkout conflict only if both write to it. On 2026-11-11 a `git add -A` swept a brand-new spec from the design chat into a commit, unreviewed. Keeping the design tab's writes outside the repo removes that risk, and the existing timestamp rule (2026-11-09) still catches a spec that changed on both sides. A git worktree for the design tab was considered and not needed, because design work writes only specs.

## 2026-11-16: G = L = 5, blunder_line = 15, four difficulty buckets, no "only good move" checkbox
Asked: The questions that needed the full bank's data: the values of G and L (move acceptance), `blunder_line` and the difficulty buckets (scoring). Also whether the "only good move" checkbox is worth keeping, now that the data shows what it measures.
Chose (user, in the design chat; specs Last revised 2026-11-16T12:45-08:00):
- **G = L = 5** win-% points (move acceptance §9). A move is acceptable if it loses at most 5 win-% against the best move, about half a pawn near equality. G has no effect while G ≥ L, but the gap test stays in the code. In text and on screen, G is called **"Max Single Drop"** and L **"Max Below Best"** (§2). Whether to rename the config keys is still open; the placeholder keeps `G` and `L` with the names as comments.
- **`blunder_line` = 15** (scoring §6): a close miss loses more than 5 and at most 15 win-%, and a blunder loses more than 15.
- **Difficulty buckets 1 / 2–4 / 5–9 / 10+** (scoring §3): `scoring.difficulty_buckets` becomes `[1, 4, 9]`.
- **The "only good move" checkbox is removed everywhere** (scoring §4 and §7, move acceptance §4 and §8, challenge mode §2 and §3), together with the claim accuracy and spotting rate figures. This supersedes the 2026-11-11 scoring decision on the claim. Only-move positions remain: they are the "1" difficulty bucket, and they still show the 2nd-best move's red arrow.
Why: See the "Why" lines in each spec. In short: one threshold is easy to explain and gives the same verdict for the same loss. With G = 3, an only-move position could hinge on a 0.33-pawn difference. A blunder should mean a clear loss of about 1.5 pawns or a dropped piece, and 15 is also where the depth-18 scoring ends. Four buckets split the openings into hard, moderate and easy. Every middlegame and endgame position is a puzzle and 99% of puzzles are only-move positions, so the checkbox there tested nothing, and showing it only in openings would give away whether a position is a puzzle.

## 2026-11-16: The game reads from the bank (pipeline step 6, part 1 of 3)
Asked: How the game should serve bank positions and show move acceptance §8, and what to do about details no spec covers yet.
Chose (plan approved by the user; details flagged in the PR):
- **Step 6 is split into 3 PRs:** the game from the bank with the §8 display, then recording attempts, then the Stats page.
- **Playable positions** are the ones with stored scores for the current engine version. That leaves out the 2 boards with no legal moves (the checkmates ending Fool's Mate and Sea-Cadet Mate). The positions one move earlier, with the mate to find, are served (#51 and #4781).
- **No engine runs in the game.** `chess_training/engine.py`, its tests, `engine.multipv` and the 4 hardcoded positions (`positions.py`) are removed. Stockfish is still downloaded for the batch analysis. A git revert brings the live engine back if it is ever wanted.
- **Placeholders, not settled (STATUS.md P4, for the design chat):**
  - the next position is uniformly random over every playable position (`game.position_choice: random`), about 61% openings;
  - before the move, the page shows only the phase and the opening name; puzzle theme tags stay hidden because they would give the answer away;
  - promotion is still always to a queen.
- **Display details (Claude):**
  - arrows green, blue and yellow for acceptable moves 1–3, pale green for the rest with "show all", red for the 2nd-best move in an only-move position;
  - the toggle appears only when the set is larger than `game.max_arrows` (3);
  - when the best move mates and the 2nd-best doesn't, the 2nd-best's label reads "misses the mate", as the verdict does;
  - `?id=<position id>` in the page URL serves one bank position, for checking.
- **The database and settings are FastAPI dependencies,** so tests play made-up positions inside a rolled-back transaction. A legal move without a stored score answers 409, and a missing database answers 503.
Why: Stored scores keep the verdict, the arrows and scoring consistent (pipeline spec §6). Using "has stored scores" as the playable test needs no extra list and also covers positions analysis couldn't score. The P4 questions belong to the design chat, so each placeholder is one config value or one function.

## 2026-11-11: Scoring build details
Asked: Details scoring_spec leaves open while building §1–§7.
Chose (Claude, flagged in PR #25):
- **Difficulty and only-move** use each position's acceptable set under the current G and L, when the figures are made. Each stored result keeps the rule that judged it until `--recompute`.
- **Minimums:** claim accuracy needs `min_attempts` claims, and the spotting rate needs `min_attempts` only-move positions seen.
- **Recent claim figures** use the same last-50 window as accuracy.
- **Output:** the figures are available as JSON (`/api/stats`) and as a text report (`python -m chess_training.scoring`). The Stats page waits for step 6.
- **Recompute** re-judges with the current engine version's scores and updates `engine_version`.
- **New config:** `scoring.recent_window: 50` and `min_attempts: 10` (both decided values), and `difficulty_buckets: [1, 4]` (a placeholder).
Why: Using the current acceptable set keeps difficulty consistent with the verdicts the player sees today. Counting each claim figure against its own denominator is what §2's minimum means for claims.

## 2026-11-11: The attempts table (scoring §7)
Asked: How to store the player's attempts for scoring.
Chose (Claude, flagged in PR #24; the columns follow scoring §7):
- **One row per move:** position, UCI and SAN, `played_at`, `mode` (normal or challenge), `challenge_repeat`, `side`, `claimed_only_move`, `result` (acceptable / close miss / blunder), `win_loss` and `engine_version`.
- **Checks:** a repeat is only allowed in challenge mode, and `win_loss` can't be negative.
- **Not stored:** phase, opening family, difficulty and themes. They're looked up from the position, as §7 says.
- **The position link uses ON DELETE RESTRICT,** not CASCADE. A position the player has attempted can't be deleted.
- **No player column:** accounts are out of scope, so there's one local player.
Why: The attempt history is the player's own data and must not vanish when a position bank import is undone. The cost: the importers' rollback SQL fails for attempted positions, which is the safe direction. `engine_version` records which stored scores judged each attempt, so recomputing later knows what changed.

## 2026-11-11: Missing a forced mate is always a blunder
Asked: When the best move forces mate, a big non-mating move (e.g. +8, about 95 win-%) is only about 5 win-% below the mate (about 100). So scoring spec §6's split at `blunder_line` (15) counted it as a close miss. Should missing a forced mate always be a blunder?
Chose (user): Yes. When the best move forces mate, any move that doesn't mate is a blunder, whatever its score and wherever `blunder_line` is. Built in `chess_training/acceptance.py` as `miss_kind()`, which the tuning report uses now and scoring will use later. Scoring spec §6 is updated (Last revised 2026-11-11T14:16-08:00).
Why: Missing a forced mate is exactly the tactic the player failed to see. Win % hides that, because every winning position is close to 100%.

## 2026-11-11: Move acceptance build details
Asked: Details the move acceptance spec leaves open while building §2, §4, §6 and §7.
Chose (Claude, flagged to the user in the PR):
- **Ranking:** forced mates first (sooner first), then centipawns, then being mated (later first). Ties are broken by UCI, so the order is stable. Win % is used only for the G and L tests.
- **The verdict's rank** ("7th of 12") counts among all legal moves. Its win-% loss is measured from the best move, from ≈100 when that move mates.
- **A rare edge case:** when every move gets mated, the moves are compared by win % (all ≈0), so all are acceptable, as §7 says.
- **The tuning report adds:**
  - the blunder_line split (scoring spec §6 asked for it);
  - G × L grids for all positions and for openings only.
- **Config:** `scoring.blunder_line: 15` is added now (a placeholder) for the report. Its rule `blunder_line <= analysis.deep_margin` is only a comment for now. The check belongs in `analysis.check_config`, which stays untouched while the analysis runs.
- **Missed mates:** the verdict reads "Not acceptable (misses the mate)" instead of a win-% loss, because win % can't show it (a +25 move is about 100 win-% too). Whether a missed mate counts as a blunder in scoring is sent to the design chat.
- **Report details:**
  - positions with both an opening and a puzzle source count as openings in the openings-only grid;
  - the "of N positions" denominator leaves out checkmate and stalemate positions.
- **Not built yet:** the §8 display, which comes with pipeline step 6.
Why: A deterministic order keeps verdicts stable between runs. The opening grid is there because puzzles are about 99% only-move positions whatever G and L are, so an overall grid hides what G and L do.

## 2026-11-11: Move acceptance is ready to build with its placeholders
Asked: Move acceptance still had G, L and the caching question open. Should building wait for them?
Chose (user, in the design chat; spec Last revised 2026-11-11T13:46-08:00): No. The spec is **ready**. Build with G = 5 and L = 6 as placeholders, and tune them in a later design chat using the §6 tuning report once the full analysis has run. Caching the acceptable-set size is a performance detail: measure it once built and report back.
Why: G and L can only be tuned with real acceptable-set sizes, which need the tuning report, which needs move acceptance built. Waiting would block everything.

## 2026-11-11: Scoring is accuracy %, not points (new scoring spec from the design chat)
Asked: How the player's progress is measured. This was the old P3 question: points for acceptable moves and for moves outside the set, scoring the "only good move" claim, and an overall points system.
Chose (user, in the design chat; specs/scoring_spec.md, Last revised 2026-11-11T13:46-08:00, status **ready**):
- **§1 Measure:** accuracy %, which is acceptable moves ÷ moves played. There are no points, no running score and no streaks, and a rating is set aside.
- **§2 Two figures:** all-time, and recent = the last 50 attempts in each group (`scoring.recent_window`). Groups with fewer than 10 attempts show "not enough data yet" (`scoring.min_attempts`).
- **§3 Breakdowns:** by phase, opening family (the primary name before the colon), side, difficulty (acceptable-set size) and puzzle theme (motif tags only). There is no source breakdown.
- **§4 The "only good move" claim** is about the position, and is measured on its own:
  - claim accuracy = correct claims ÷ claims;
  - spotting rate = correct claims ÷ only-move positions seen.
- **§5 Which attempts count:** every attempt in both modes, except a challenge-mode repeat. Repeats are still stored and marked.
- **§6 Misses:** a non-acceptable move is a **close miss** if it is at most `blunder_line` win-% points below the best move, and a **blunder** otherwise. Figures are shown as acceptable / close miss / blunder shares.
- **§7 What each attempt records:**
  - the position, the move, the time and the mode;
  - whether it was a challenge repeat, the side, and the claim;
  - the result with its win-% loss.
- **Ready now:** build with the placeholders. `blunder_line` (15) and the difficulty buckets are settled later, with G and L.
Why: See the spec's "Why" lines. Accuracy shows understanding directly, and the breakdowns find weak areas, which is the project's goal. Two claim figures catch both claiming too often and claiming too rarely. Challenge repeats test memory, not understanding. The close miss / blunder split tells "nearly right" apart from "missed the tactic".
Note: the 13:27 draft of this spec reached main inside PR #20 by accident. An intermediate 13:29 copy was reviewed but overwritten before it was committed. PR #21 imports 13:46.

## 2026-11-11: From the design chat: forced mates, challenge pass rule, what the player sees
Asked: Three open questions in move_acceptance_spec: how to treat mates, whether challenge mode's pass rule becomes "in the acceptable set", and whether to show the whole acceptable set or the top 3. The design chat answered them, and the updated specs (Last revised 2026-11-11T13:20-08:00, newer than the repo copies) replaced the repo copies.
Chose (user, in the design chat):
- **Forced mates (move acceptance §7):** if the best move forces mate, the acceptable set is exactly the moves that also force mate, at any length. A non-mating move is never acceptable then, and G and L don't apply.
- **Challenge mode pass/fail (challenge mode §3):** a move passes if it is in the acceptable set, using the same function as normal mode's verdict.
- **Display (move acceptance §8):**
  - arrows for at most 3 acceptable moves;
  - an always-shown verdict on the player's move;
  - a count line;
  - a "show all" toggle;
  - in only-move positions, the 2nd-best move with a red or grey arrow and what it loses.
Why: See the "Why" lines in both specs. In short: a slower mate still wins by force, one rule everywhere keeps the verdict and pass/fail consistent, and the old top 3 disagreed with the acceptable set.

## 2026-11-11: Batch analysis details
Asked: Spec §6 leaves some details open: what "well above L" means for the deep-pass margin check, how to keep results reproducible across parallel workers, which "first 100 positions" to time, and how many workers to use.
Chose (proposed in the build plan, approved by the user):
- The check is deep_margin ≥ 2 × L, and it fails at startup otherwise. G and L are now in `config.yaml` (`move_acceptance`), marked as placeholders from the draft move acceptance spec.
- Every position starts a new UCI game, so the hash is cleared, and each engine uses 1 thread. A position's scores therefore don't depend on which worker ran it or what it ran before.
- Positions are processed in a fixed shuffled order (md5 of `fen_key`). The first 100 then mix openings and puzzles and all three phases, and the full run resumes in the same order.
- 10 worker processes on this 12-core machine.
- The quick pass is one MultiPV search over all legal moves, and the deep pass is one MultiPV search restricted to the candidate moves. A move that MultiPV misses gets scored on its own.
- The win-% curve lives in `chess_training/winpct.py` for move acceptance to reuse.
Why: 2 × L leaves a clear safety band between "might be acceptable" and "skipped by the deep pass". Clearing the hash per position is what makes the 1-thread rule actually reproducible. A shuffled order makes the timing sample representative. Both passes as single searches avoid running one search per move.

## 2026-11-11: Endgame rule: a side without a queen may have 3 pieces
Asked: The puzzle importer's phase check found Lichess calling 1,000 of the 5,000 sampled puzzles endgames where we said middlegame. 900 of them had 3 pieces against 3 or 2. The options were to raise the limit to 3, to allow 3 only without queens, or to keep 2. A follow-up asked whether "without queens" applies per side or to the whole board.
Chose (user): 3 pieces without queens, **per side**. A side passes the endgame test with at most 2 pieces, at most 8 points, or no queen and at most 3 pieces, and both sides must pass. So Q+R v R+B+N is an endgame, and Q+R+B v Q+R+N is not. The limit is `phase.endgame_max_pieces_per_side_without_queen: 3`. A new `chess_training/relabel_phases.py` recomputes every label after a rule change. It treats a position as "from a named line" if it has any `source = 'opening'` row, the same as the importers, and takes the move number from `positions.fen` (the FEN as first seen). To undo the rule, set the no-queen limit to 2 and relabel: with 2 it adds nothing to the 2-piece test. This supersedes the 2-piece-only rule from 2026-11-09 for queenless sides.
Why: Positions like R+B+N v R+B+N play like endgames, but with queens on, 3 pieces still feel like a middlegame. That's why 3 was rejected outright on 2026-11-09. Result: 298 positions were relabelled middlegame → endgame, and the disagreement with Lichess fell to 702, almost all with queens on.

## 2026-11-11: The 11 unplaced Lichess tags are not themes
Asked: Should any of advancedPawn, attackingF2F7, castling, enPassant, exposedKing, kingsideAttack, queensideAttack, promotion, underPromotion, collinearMove, defensiveMove count as motif themes? Earlier today this was a placeholder.
Chose (user): None of them. They stay in their own `puzzles.themes.unplaced` list in `config.yaml`, which the code treats as not themes. The earlier entry's placeholder is now decided.
Why: Keeping the theme set to clear tactical motifs and mate patterns means challenge mode won't call puzzles "similar" for broad features like a kingside attack or a castling move.

## 2026-11-11: Puzzle sample: unplaced theme tags, even band totals, pinning the dump
Asked: (1) Lichess's theme file has 11 tags that spec §5 places neither as motif themes nor as not-themes: advancedPawn, attackingF2F7, castling, enPassant, exposedKing, kingsideAttack, queensideAttack, promotion, underPromotion, collinearMove, defensiveMove. (2) "Fill the rest evenly across 200-point rating bands" can mean splitting the remaining slots equally, or making the final totals even. The floor picks cluster around common ratings. (3) Lichess serves only the latest puzzle dump, at a fixed URL. How do we keep imports reproducible?
Chose: (1) The user chose to treat them as not themes for now (placeholder). They are kept in `puzzles.themes.unplaced` in `config.yaml`, so moving a tag to `motif` is a one-line change. The question goes to the design chat. Clear tactical motifs (fork, pin, sacrifice, deflection, hangingPiece, and so on) and every named mate pattern plus mateIn1–5 count as themes. (2) The user chose even final totals: water-filling over bands, counting the floor picks. A band short of puzzles gives its share to the others, and a leftover slot goes to the lowest band. (3) The SHA-256 and date of the 2026-11-01 dump are pinned in `config.yaml`. A newer dump fails the check until it is re-pinned on purpose. The sampler sorts candidates by PuzzleId and uses one numpy Generator with the configured seed, and the floor is filled rarest theme first.
Also, while building (Claude's reading of spec §3 and §5, flagged to the user): (4) A board first added by the puzzle importer is labelled without the named-line test (`from_named_line=False`), because a puzzle doesn't come from a named opening line. A board that is already in the bank keeps its row, phase and names, and the puzzle only adds a source row. (5) The sample is reproducible as long as the dump, the seed and numpy's version (pinned in `uv.lock`) all stay the same. NumPy guarantees its random stream only within one version.
Why: (1) Keeping the theme set narrow until decided means challenge mode won't call puzzles "similar" for broad tags like kingsideAttack. (2) The old placeholder's aim was an even spread across ratings. Even final totals meets that whatever the floor picks did. (3) The same dump with the same seed gives the same sample. A silent monthly change would change it. (4) The opening importer runs over every named line anyway, so a board that is also on a named line through move 10 gets its opening label from there.

## 2026-11-11: Puzzle OpeningTags get their own column
Asked: Spec §5 says to store each puzzle's Lichess `OpeningTags`, but §2 has no column for them, and `positions.opening_name` is reserved for our own naming (§4). Where should they go?
Chose (user): A new nullable `text[]` column, `position_sources.puzzle_opening_tags`, added by migration 0002 in its own PR before the puzzle importer. Rejected: skipping it for now, or sending it to the design chat.
Why: The tags belong to the puzzle's source game, not to the board, so they sit with the other `puzzle_*` source fields. Keeping them out of `opening_name` means our naming rule stays the only thing that names a position.

## 2026-11-11: Opening importer: ECO per source row, the move-10 cutoff, name ties
Asked: (1) Under option A (an opening's `source_ref` is the moves played so far), several named lines can share one source row. Which ECO code goes in `opening_eco`? (2) Does "up to move 10" include Black's 10th move? (3) Which name is primary when two are equally specific?
Chose: (1) The user chose the ECO of the line whose end position matches exactly, otherwise the nearest named ancestor on the path. This is the same rule as the naming in spec §4, applied to one move sequence. (2) and (3) were proposed in the build plan and approved by the user. (2) Yes: at most 20 half-moves, set by `openings.max_fullmove: 10` in `config.yaml`. (3) The alphabetically first name. Also: the source is pinned to lichess-org/chess-openings commit 3ba6b20 with a SHA-256 for each TSV, the same way as Stockfish. The importer upserts, so re-running it changes nothing, and a position keeps the FEN it was first imported with.
Why: (1) The ECO then always agrees with the name the player sees for that move sequence. (2) Black's 10th move completes move 10, and both sides get the same depth. (3) A tie-break has to be deterministic so that imports can be reproduced. Alphabetical is the simplest.

## 2026-11-09: Phase labels: endgame beats opening, and a piece count joins the points rule
Asked: The spec's phase rule (§3) didn't say which label wins when a position meets both the opening and the endgame test. Its points-only endgame rule (at most 8 points per side) labelled queen endings (9) and double-rook endings (10) as middlegame.
Chose (user): Endgame is checked first and beats opening. A side also counts as endgame material with at most **2 pieces** (queens, rooks, bishops, knights), even if their points are higher. The limit was picked from 1, 2 or 3 per side: 1 would still leave double-rook endings as middlegame, and 3 would call positions like Q+R+B v Q+R+N endgames. All numbers are in `config.yaml`.
Why: Few pieces left is what makes an endgame, more than the points they're worth. Note: with these numbers the points test never adds a case the piece count doesn't already cover, because three pieces are at least 9 points. It's kept in case the limits change.

## 2026-11-09: Opening source_ref is the moves played so far; position bank column types
Asked: (1) The spec made (`source`, `source_ref`) unique, with an opening's `source_ref` being "the line's PGN". But one line produces a position after every half-move, so they would all share it and break the rule. (2) Which column types to use for the position bank.
Chose: (1) Option A (user's choice): an opening's `source_ref` is the moves played to reach that position, as PGN movetext. The unique rule stays as written. Rejected: B, keeping the full line's PGN and widening the rule to include `position_id` (about 1,500 source rows for 1.e4 alone); C, deferring to the design chat. (2) Fixed-value columns (`side_to_move`, `phase`, `source`) are text with CHECK constraints, not Postgres enums. Lists are `text[]`. `pawn_fingerprint` is JSONB as a placeholder until challenge mode defines it. CHECK constraints make sure exactly one of `score_cp` and `score_mate` is set, and that the fingerprint and its version are filled together. Child rows cascade on delete. Tables are defined in `chess_training/db.py` and Alembic targets them, so CI's `alembic check` catches drift.
Why: (1) Lines sharing their first moves share one source row, so there are fewer rows and no duplicates, and the rule from the spec stays. (2) CHECK constraints are easier to extend than enum types (adding `game` as a source later is a one-line change). JSONB avoids committing to a fingerprint design early.

## 2026-11-09: Specs carry a "Last revised" timestamp, and the newer copy wins
Asked: Specs should be dated so it's clear when each was last edited. If the user later hands over a spec with the same file name, how does Claude tell which copy is newer?
Chose: Every spec has `**Last revised:** YYYY-MM-DDTHH:MM±HH:MM` (ISO 8601 local time with UTC offset) under its title. Claude updates it on every spec edit, including status-line changes, and uses the same value in the spec log. For an incoming spec with the same name, Claude compares the timestamps as moments in time. If the incoming copy is newer, it replaces the repo copy and keeps its own timestamp. If it's older, the same time with different content, or has no timestamp, Claude shows what differs and asks. Rules in CLAUDE.md; the overview in specs/spec_log.md now shows the full timestamp.
Why: The design chat and this repo both edit specs, so the file name alone doesn't say which copy is newer. A date alone can't order two edits on the same day. The offset keeps the comparison correct if the timezone changes. Never overwriting an older-looking copy protects edits made here, such as status changes.

## 2026-11-09: Position pipeline open questions settled; spec log added
Asked: (1) The five P1 open questions in the position pipeline spec. (2) How to keep track of when each spec was written, updated and built.
Chose: (1) As answered in the design chat and recorded in specs/position_pipeline_spec.md §7: one row per unique position plus a `position_sources` table; opening names based on what has happened on the board (exact match, otherwise the nearest named ancestor; primary name plus a list of all names); a 5,000-puzzle sample after a quality filter, with at least 30 per motif theme and the rest spread across 200-point rating bands; two-pass scoring (depth 10 for every move, depth 18 for moves within 15 win-% of the best); the fingerprint filled by a backfill when challenge mode is built. The challenge mode spec now says only motif and mate-pattern tags count as themes, and a similar puzzle shares at least one of them. The pipeline spec is now **ready**. (2) `specs/spec_log.md`: an overview table, plus a dated history per spec (created / updated / status change / built, with the PR). CLAUDE.md tells every session to keep it up to date.
Why: (1) See the "Why" lines in each spec. (2) Git history shows file changes but not what changed in the design or when a spec was built, and the user wants that in one place.

## 2026-11-06: Pipeline build order, and score every move instead of judging by "top 3"
Asked: Build move acceptance before there are positions? What order for the position work? Is "top 3" the right rule for an OK move?
Chose: Build order: position bank tables → phase labeller → opening importer → puzzle importer → batch analysis → game reads from the bank. Batch analysis scores every legal move and stores raw scores in a `position_moves` table. The acceptable-move rule (gap-based, in win %) is computed afterwards from the stored scores. Details in specs/position_pipeline_spec.md and specs/move_acceptance_spec.md (both draft).
Why: G and L can't be tuned without real positions. A fixed top 3 is too generous when one move stands out and too strict when many moves are equal; the acceptable set should follow each position's own spread of scores. Storing raw scores makes the rule re-runnable without Stockfish. Lichess has about 5M puzzles, too many to analyse at several seconds each, so puzzles are sampled.

## 2026-11-06: When to write a spec vs just build
Asked: When does a feature get a spec file instead of going straight to a PR?
Chose: Write a spec when decisions are still open, the work spans several PRs or sessions, it changes the data structure, the design chat should weigh in, or the order of steps matters. Otherwise (fully decided, one PR, easy to undo) just build it, with the PR description and a decisions.md line as the record. Specs carry a status line (draft / ready / in progress / done), and CLAUDE.md tells every session not to settle a spec's open questions while coding.
Why: Specs hold plans that would otherwise scroll away in chat and keep open questions from being settled by accident, but they're overhead for small, fully decided changes.

## 2026-11-06: specs/ folder for design docs
Asked: Where should design docs from the separate design chat (Claude Desktop) live?
Chose: a `specs/` folder in the repo, one Markdown file per feature (first: `specs/challenge_mode_spec.md`). A spec can be committed before it is scheduled for development.
Why: Requirements sit where Claude Code can read them, versioned with the code, without starting implementation. Specs mark what is decided and what is still open, so open questions aren't settled by accident during coding.

## 2026-11-06: License GPL-3.0-or-later
Asked: Is a GPL-3.0 license OK, and does it block monetising later?
Chose: GPL-3.0-or-later for the whole project (LICENSE file, pyproject `license`).
Why: python-chess and chessground are both GPL, so the project must be GPL-compatible anyway, and the repo is already public. GPL doesn't forbid charging money. A hosted site's server code doesn't have to be shared under GPL-3.0 (it would under AGPL); browser JavaScript and any downloadable app would. Going closed-source later would mean replacing those two libraries.

## 2026-11-06: Stockfish pinned and downloaded by script, not winget
Asked: Install Stockfish with winget, or put it in the venv?
Chose: scripts/get_stockfish.py downloads the official Stockfish 19 release into the gitignored tools/stockfish/, verifying a SHA-256 checksum recorded in config.yaml. CI runs the same script. Engine settings: depth 18, 1 thread, 64 MB hash, multipv 3.
Why: Stockfish is a compiled program, so it can't live in the venv as a Python package. Different versions give different scores, and we'll compare stored evals with live ones, so the version must match on every machine and in CI. winget is Windows-only, updates silently and installs to a machine-specific path, and CI's apt package would be a different version. Fixed depth with one thread keeps results reproducible.

## 2026-11-06: App stack: FastAPI + chessground in a plain JS page
Asked: Web page or desktop window, and which libraries?
Chose: a web page served locally. FastAPI backend with python-chess (rules) and Stockfish (engine); the front end is one plain HTML/JS page using chessground 9.2.1 (Lichess's board) from the jsDelivr CDN, with no build step. Legal moves are computed on the server and sent to the board.
Why: The user is fine with JavaScript and wants a browser board. Good boards already exist for the browser (drag-and-drop, arrows for showing the top moves), while desktop options need custom drawing, and a web page can be hosted later with few changes. Skipping React and build tools keeps the front end small while the game logic lives in Python.

## 2026-11-06: Where training positions come from, and how phases are labelled
Asked: Should positions be generated, come from puzzles, or both? How do we label opening / middlegame / endgame?
Chose:
- Opening: generated from Lichess's named-openings list (lichess-org/chess-openings), up to move 10, storing the opening name. Train both sides.
- Middlegame / endgame: Lichess puzzles plus quiet positions sampled from real Lichess games, both from the start.
- Phase label: our own rule for every position. Opening = in a named line or before about move 12; endgame = each side has at most a rook plus a bishop or knight (Q=9, R=5, B/N=3); middlegame = the rest. Thresholds in config.yaml.
- Nice-to-have (not planned yet): extend opening lines with popular continuations from the Lichess opening explorer.
Why: The user's weak spot is the first moves against players who know theory, and puzzles rarely cover theory (their "opening" puzzles are tactics). Puzzles also always contain a trick, which would make the "only good move" checkbox trivially true, so quiet real-game positions are needed too. Generating from named lines gives the opening name for free. Most games leave known theory by about move 10, and most named lines are shorter than that, so the cap covers what people memorize. One shared phase rule keeps labels consistent across sources; openings are defined by move number or theory, not material, because exchange variations trade early but are still openings.

## 2026-11-06: Public GitHub repo
Asked: Should the GitHub repo be public or private?
Chose: Public (github.com/jtjunior16/chess_training).
Why: Branch protection on main is free only on public repos, and the code holds no secrets (gitleaks and a manual check passed; credentials live in the gitignored .env).

## 2026-11-06: Project setup choices
Asked: How should this project be set up? (/project-format-toolkit:project-starter interview)
Chose:
- Type: app
- Data storage: PostgreSQL 16 via Docker Compose + Alembic migrations (default)
- PR template: C Data
- Deploy: none
- GitHub Issues: off (default)
Why: It's an interactive game backed by a growing bank of positions, engine evals and player scores, so it's an app on Postgres; run locally until it's worth hosting.
