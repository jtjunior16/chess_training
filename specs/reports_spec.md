# Feature spec: Reports tab (first report: which piece moves when)

**Last revised:** 2026-12-18T21:23-08:00

**Status: in progress** (everything under Decided is built: the games sample and the tab; the open questions run on their placeholders; written in the dev tab from the user's decisions of 2026-12-18; every open question has a placeholder to build with)

> For Claude Code. This spec was decided by the user in the dev tab, not the design chat (the user's choice, 2026-12-18); the design chat may refine it later. Implement what's under **Decided**. Do **not** pick answers for anything under **Open questions**: use the stated placeholder, make it easy to change, and flag it. Record each decision below in the project's decision log (Question → Choice → Why).

## Summary
A **Reports** tab in the app, separate from the playing tab (find a good move and checkmate). Its first report shows, for each move number in the opening, how often each type of piece is the one moved: for example "White's move 1 is a pawn move 9 times in 10; White's move 5 is a knight 30%, a bishop 20%, a pawn 40%…". It is interactive: filters for piece type and colour, and three views of the same numbers.

## Decided (by the user, 2026-12-18)

### 1. A separate tab
The app gets two tabs: the existing one for playing (both modes) and **Reports**. Reports never change anything; they only read.

### 2. The first report: piece type by move number
- For each move number 1 to 10 **per side** (so plies 1 to 20), the share of moves made with each piece type: pawn, knight, bishop, rook, queen, king. Piece colour of the board square (light/dark bishop) is ignored: a bishop is a bishop.
- Each move number shows how many moves it is based on, because later moves rest on fewer games or lines.

### 3. Two data sources, chosen in the report
- **Real games:** a sample of rated games from the Lichess games database (CC0), read for their first moves only. Counting needs only the move text, no engine.
- **Book lines:** the opening lines already in the bank (`position_sources` with source `opening`), counting each line once. These describe opening theory, not what players play; the report says so.

### 4. Filters
- **Piece type:** multi-select; the views show only the selected types.
- **Colour:** White, Black, or both.

### 5. Three views of the same numbers
1. **Multi-line chart:** x = move number, y = % of moves, one line per piece type.
2. **Heatmap table:** rows = piece types, columns = move numbers, each cell shaded by its % with the number printed in it.
3. **100% stacked bars:** one bar per move number, split into the piece types.

Why the extra views: the line chart shows each piece's trend; the heatmap gives the exact numbers at a glance; the stacked bars show each move's mix, the way the user first described it.

## Data (measured 2026-12-18)
- The Lichess games file for November 2026 is 30.9 GB. Streaming only its first 100,000 games downloads about 33 MB and takes about 4 s. Their speeds: blitz 41%, bullet 35%, rapid 15%, the rest tournament and ultrabullet games.
- 100,000 games make each share accurate to about ±0.3 percentage points (95%); 10,000 would give about ±1 point. The user chose 100,000.
- The bank's book lines: 2,472 lines that aren't the start of a longer line (8,499 stored in all, counting every step). Only 173 reach White's move 10.

## Open questions (do not decide. Use the placeholder and make it configurable)

| Question | Placeholder for now |
|---|---|
| Which games | The first 100,000 rated games of the November 2026 file, all speeds. They all come from the month's first hours. Config: month and game count. |
| How the games file is pinned (the whole file can't be checksummed without downloading 31 GB) | A SHA-256 of the text of the games taken, kept in config; a changed file fails the check. |
| Speed or rating filters | Not built. Each game's speed and both ratings are stored so they can be added. |
| How castling counts | Its own type, "Castle", separate from King. |
| What "both colours" means | Both sides' moves pooled for each move number (White's move 5 and Black's move 5 together). |
| Book lines: every stored step, or only complete lines | Only lines that aren't the start of a longer line (2,472), so a long line isn't counted again through its own earlier steps. |
| How many move numbers | 10 per side, a config value. |
| Default view, source and filters | The line chart; real games; all piece types; both colours. |
| Chart library | Chart.js, pinned from a CDN like chessground. The heatmap is a plain HTML table. |
| Tab layout | "Play" and "Reports" links at the top of both pages. The reports page is its own URL (`/reports`). |
| Choices remembered between visits | No. |

## Out of scope for now
- Other reports (the tab is built so more can be added)
- Speed, rating or opening filters
- Sampling games across the whole month (needs the full 31 GB file)
- Exporting the numbers
