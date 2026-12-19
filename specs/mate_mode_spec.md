# Feature spec: Checkmate mode (mate in N)

**Last revised:** 2026-12-18T20:27-08:00

**Status: in progress** (parts 1 and 2 of 3 built: solution lines stored, migration 0005; new mate puzzles imported for checkmate mode only; every open question has a placeholder to build with)

> For Claude Code. This spec comes from the design chat. Implement what's under **Decided**. Do **not** pick answers for anything under **Open questions**: use the stated placeholder, make it easy to change, and flag it. Record each decision below in the project's decision log (Question → Choice → Why).

## Summary
A second way to play, next to the current "find a good move" game. The player is given a position where they can force checkmate in N moves, and must find the mate. They choose which levels to practise (mate in 1, 2, 3, 4, 5+), one, several or all of them. Mate in 1 means finding the single move that checkmates. In mate in 2 or more, the app plays the defender's replies, and the player must keep finding the right moves until checkmate.

## Decided (by the user, 2026-12-18)

### 1. A separate mode with a toggle
Checkmate mode is its own mode, separate from the find-a-good-move game. The page has a toggle to switch between the two.

### 2. Levels
Five levels: **mate in 1, 2, 3, 4, and 5+**. 5+ holds every mate of 5 or more moves. The player picks the levels to play with a multi-select (any combination, or all).

Why: the supply thins out fast after mate in 4 (see Data below). Mates of 6 to 10 moves number about 1,400 in total, too few to be levels of their own, and the longest mate in the source is 10 moves. Lichess groups them the same way: its `mateIn5` tag means "mate in 5 or more".

### 3. Which moves count as correct: the Lichess rule
Each of the player's moves must match the puzzle's stored solution, **except that any move that gives checkmate is always accepted**. The defender's replies come from the stored solution. No engine runs while playing.

Why: this is how Lichess judges its own puzzles. Accepting any move that still mates in time would need Stockfish to check every alternative for every position, either in a batch run of hours or live while playing. The bank's data suggests little is lost, at least on the first move: of its 885 mate-in-2+ puzzles, Stockfish's stored scores find exactly one first move that forces mate in 882 (and none at depth 18 in the other 3).

### 4. Source: Lichess puzzles with their solution lines
The puzzles come from the pinned Lichess puzzle dump the project already uses (`data/raw/puzzles/lichess_db_puzzle.csv.zst`), using the tags `mateIn1` to `mateIn5`. The level comes from the tag, and the exact N of a 5+ puzzle comes from its solution length. The solution line must be stored, which today's bank does not do, so this needs a migration.

**How the line is read.** As in the main bank (pipeline spec §5), the first move in the dump's `Moves` is the opponent's move: the puzzle starts in the position after it, and that move is shown as the last move played. The moves after it alternate player, defender, player…, so a mate in N has 2N − 1 moves after the opponent's move, and the last one gives checkmate.

### 5. The pool of mate puzzles: existing ones in both modes, new ones in checkmate mode only
- **Mate puzzles already in the bank** (1,848 of the 5,000 puzzles have a `mateIn` tag) stay in the find-a-good-move game unchanged, and are also served in checkmate mode. Their solution lines are filled in from the pinned dump, matched by Lichess puzzle id (`position_sources.source_ref`).
- **Newly imported mate puzzles** are served **only in checkmate mode**, for now. They get **no Stockfish analysis**: the batch analysis skips them, and the main game never serves them (it only serves positions with stored scores, so this holds as long as they are not analysed).
- The import skips puzzles already in the bank (same puzzle id). A bank position is unique, so a new puzzle whose position is already in the bank is linked to that position rather than added twice.

Why: checkmate mode needs no engine scores, so analysing the new puzzles (several hours of batch analysis) would only matter for the main game, and the user chose to keep them out of it for now. The existing mate puzzles stay where they are so nothing already built or scored changes.

### 6. Sampling within a level: random
Within each level, puzzles are drawn at random (seeded, so the import can be reproduced), after the same quality filter as the main bank (NbPlays ≥ 100, Popularity ≥ 80). No balancing by rating.

## Data (measured by the dev tab and the design chat, 2026-12-18)

Mate puzzles in the dump that pass the bank's current quality filter (NbPlays ≥ 100, Popularity ≥ 80):

| Level | Puzzles in the dump | Already in the bank | Median rating in the bank |
|---|---|---|---|
| Mate in 1 | 621,495 | 963 | 639 |
| Mate in 2 | 590,400 | 631 | 996 |
| Mate in 3 | 158,100 | 159 | 1404 |
| Mate in 4 | 25,212 | 53 | 1790 |
| Mate in 5+ | 5,827 | 42 | 2119 |

5+ by real length: 5: 4,434 · 6: 1,001 · 7: 308 · 8: 65 · 9: 15 · 10: 4. Nothing is longer than 10.

The bank has 1,849 positions whose best move forces mate according to Stockfish (1: 965 · 2: 632 · 3: 158 · 4: 53 · 5: 31 · 6: 7 · 9: 2 · 10: 1), almost all of them the mate-tagged puzzles above.

## Open questions (do not decide. Use the placeholder and make it configurable)

| Question | Placeholder for now |
|---|---|
| How many puzzles to import per level | 5,000 new each for mate in 1–4, and all of 5+ (5,827, less those already in the bank). Config values. |
| How the next puzzle is chosen from the selected levels | Pick one of the selected levels at random (equal share), then a random puzzle in it. |
| Default level selection | All five levels selected. |
| After a wrong move | The puzzle ends as failed, and the page shows the solution line. A "Next puzzle" button follows. |
| What the page shows before a move | Side to move and "Mate in N", with the exact N for 5+ puzzles (e.g. "Mate in 6"). |
| What the page shows after a solve | "Solved" and the moves played. |
| Promotion (the main game always promotes to a queen, but some mates need an underpromotion) | If the player's move has the same from and to squares as the solution's, use the solution's promotion piece; otherwise a queen. (This means an underpromotion can't be missed. A promotion picker would test it; not built for now.) |
| Recording attempts and the Stats page | Not recorded yet (`attempts.mode` allows only `normal` and `challenge` today). |
| Where the toggle and level checkboxes sit, and whether choices are remembered | Two buttons at the top ("Find a good move", "Checkmate"); level checkboxes under them in checkmate mode; not remembered between visits. |
| Serving the new mate puzzles in the find-a-good-move game later | Not served. Running the batch analysis on them would make them playable there with no code change. |

## Out of scope for now
- Accepting alternative moves that still mate in time (would need Stockfish, see §3)
- Timed or rated play, streaks, points
- Mixing checkmate puzzles into challenge mode
- Generating mate positions from our own games or analysis
- Balancing difficulty by puzzle rating within a level
