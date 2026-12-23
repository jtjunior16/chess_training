# Feature spec: Colour code (attacked squares on the board)

**Last revised:** 2026-12-23T14:17-08:00

**Status: in progress** (everything under Decided is built; the open questions run on their placeholders; written in the dev tab from the user's decisions of 2026-12-23)

> For Claude Code. The user decided this spec in the dev tab, not the design chat (the user's choice, 2026-12-23). The design chat may refine it later. Implement what's under **Decided**. Do **not** pick answers for anything under **Open questions**: use the stated placeholder, make it easy to change, and flag it. Record each decision below in the project's decision log (Question → Choice → Why).

## Summary
A **Colour code** switch colours the squares that pieces attack, with one colour per piece type. It makes visible what strong players see at a glance: which squares each piece covers, and how many pieces cover a square. It is a way of looking at the board, not a game of its own, so it works in every mode.

## Decided (by the user, 2026-12-23)

### 1. A switch, not a mode
A **Colour code** checkbox applies to whatever is on the board: Find a good move, Checkmate, and the Analyze board (§7 of analysis_spec), including stepping and exploring. Option B, a third mode with its own board, was considered and not chosen.

### 2. Which squares a piece attacks
- **Pawn:** its two diagonal capture squares only, not the square in front. Example: a white pawn on e4 colours d5 and f5.
- **Knight:** every square it can jump to. Nothing blocks a knight.
- **Bishop, rook, queen:** along each line up to and **including** the first piece hit, then the line stops (line of sight). The first piece's square is coloured whether it is an enemy (attacked) or the piece's own side (defended).
- **King:** its 8 neighbouring squares.
- A square counts as attacked even if the attacking piece is pinned. This is the usual chess meaning of "attacks".

### 3. One colour per piece type

| Piece | Colour |
|---|---|
| Queen | Red |
| Rook | Purple |
| Bishop | Blue |
| Knight | Green |
| Pawn | Yellow |

The exact shades are tuned so that each pair stays distinct for colour-blind players. Red and green are the riskiest pair, so they must also differ in brightness.

### 4. Four styles for squares with several attackers, switchable at any time
- **Dots:** each attacking piece adds a small dot in its colour inside the square. Two attackers make two dots.
- **Strongest:** the square is tinted in the colour of its strongest attacker only (open question "strongest").
- **Weakest** (added by the user, 2026-12-23): the square is tinted in the colour of its least valuable attacker: pawn, knight, bishop, rook, queen, then the king last. In some positions a pawn covering a square matters more than the queen covering it.
- **Split:** the square is divided evenly among its attackers' colours. Two attackers split it into two halves, corner to corner. Three attackers make three equal slices, and so on.

### 5. Whose attacks: mine, the opponent's, or both
- **Mine:** the side the player is solving for, even after the opponent replies.
- **Opponent's:** the other side, drawn in the chosen style.
- **Both:** the player's attacks in the chosen style. The opponent's attacks show as a thin ring around the square's edge, in the colour of the opponent's strongest attacker there (its weakest when the style is Weakest). A square with both fill and ring is contested. The user expects Both may be too busy; it is built so it can be judged on the board.

### 6. Display
- The colours sit under the pieces, so pieces stay fully visible.
- They redraw after every change on the board: a move, the opponent's reply, Retry, Next, stepping a line, exploring.

### 7. Threats view (added by the user, 2026-12-23)
A fifth option in the style picker, for exchange maths: is a piece overloaded or hanging?
- Only squares **with a piece on them** that is attacked are coloured:
  - **red:** the player's piece, attacked by the opponent;
  - **orange:** an opponent piece the player attacks.
- **Attackers:** one dot each along the square's top edge, in the attacking piece's colour from §3, weakest first.
- **Defenders:** pieces of the same side as the attacked piece that cover its square. One ring each along the bottom edge, also in piece colours.
- **Batteries count**, for attackers and defenders (the user's decision). From the square outwards along each line, a piece that attacks along that line counts, and so does every line piece of the same side lined up behind it: queen behind bishop, rook behind rook, a bishop behind a pawn. This differs from §2, where line of sight stops at the first piece; the other styles keep §2.
- Threats always shows both sides, so "Whose attacks" (§5) doesn't apply while it is chosen.

## Open questions (with placeholders)

| Question | Placeholder |
|---|---|
| The king's colour (the user named five pieces) | Orange |
| What "strongest" means | The most valuable piece: queen > rook > bishop > knight > pawn > king. The king counts last because it can't safely capture a defended piece. |
| Defaults | The switch starts off; style Dots; Show Mine. All three are remembered in the browser. |
| Where the controls go | In the bar under the board, next to Auto-next |
| Puzzles played with colours on | Not marked differently. This matters once attempts are recorded (scoring step 6 part 2): they may need a flag, or may not count. |
| Opacity and dot size | Chosen so the board's own light and dark squares stay readable |
| Threats: the exact red and orange | Red #d62828 and orange #f6a33b, differing in lightness; the piece on the square (yours or theirs) is the first cue |
| Threats: pinned attackers and the king as a defender | Both count. Pinned pieces still "attack" (§2), and the king counts though it can only recapture on an unguarded square |
