"""Reports (specs/reports_spec.md). Read-only: nothing here writes to the database.

First report, "which piece moves when" (§2): for move numbers 1..N per side, how many moves were
made with each piece type, from one of two sources (§3):
- "games": the Lichess games sample (chess_training/games.py, scripts/get_games.py);
- "book": the bank's opening lines.

The API returns counts, not shares; the page divides by the move number's total. So every view
and the colour filter work from the same numbers, and "both colours" (PLACEHOLDER: both sides'
moves pooled per move number) is just a sum.

PLACEHOLDERS (open questions in the spec):
- castling counts as its own type, "Castle", separate from King (`piece_of`);
- book lines: only lines that aren't the start of a longer line (`complete_lines`);
- how many move numbers: config.yaml `games.plies` / 2.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from sqlalchemy import Connection, select

from chess_training.db import position_sources
from chess_training.games import GamesSettings
from chess_training.games import load as load_games

# Fixed order: it is also the colour order on the page (a piece keeps its colour when filtered).
PIECES = ("Pawn", "Knight", "Bishop", "Rook", "Queen", "King", "Castle")
_LETTER = {"N": "Knight", "B": "Bishop", "R": "Rook", "Q": "Queen", "K": "King"}
SOURCES = ("games", "book")


def piece_of(san: str) -> str:
    """The piece type a SAN move moves. Castling is its own type (spec placeholder)."""
    if san.startswith(("O-O", "0-0")):
        return "Castle"
    return _LETTER.get(san[:1], "Pawn")


def complete_lines(lines: Iterable[Sequence[str]]) -> list[tuple[str, ...]]:
    """Lines that aren't the start of another line, each once (spec placeholder).

    The bank stores a source row for every step of an opening line, so without this a long line
    would be counted again through each of its own earlier steps.
    """
    unique = {tuple(line) for line in lines if line}
    prefixes = {line[:k] for line in unique for k in range(1, len(line))}
    return sorted(unique - prefixes)


@dataclass
class PieceByMove:
    source: str
    moves: int  # move numbers per side
    lines: int  # games or book lines counted
    # side -> {"n": [moves counted per move number], "counts": {piece: [count per move number]}}
    sides: dict[str, dict]
    description: str = ""  # one line for the page: what was counted

    def as_dict(self) -> dict:
        return {
            "source": self.source,
            "description": self.description,
            "moves": list(range(1, self.moves + 1)),
            "lines": self.lines,
            "pieces": list(PIECES),
            "sides": self.sides,
        }


def piece_by_move(source: str, lines: Sequence[Sequence[str]], moves: int) -> PieceByMove:
    """Count the piece type of every move up to move number `moves` per side."""
    sides = {
        side: {"n": [0] * moves, "counts": {p: [0] * moves for p in PIECES}}
        for side in ("white", "black")
    }
    for line in lines:
        for ply, san in enumerate(line[: 2 * moves]):
            side = sides["white" if ply % 2 == 0 else "black"]
            i = ply // 2
            side["n"][i] += 1
            side["counts"][piece_of(san)][i] += 1
    return PieceByMove(source, moves, len(lines), sides)


def book_lines(conn: Connection) -> list[tuple[str, ...]]:
    rows = conn.execute(
        select(position_sources.c.moves_to_position).where(position_sources.c.source == "opening")
    ).scalars()
    return complete_lines(rows)


def game_lines(settings: GamesSettings | None = None) -> list[list[str]]:
    """The games sample's opening moves. Raises FileNotFoundError if it hasn't been fetched."""
    return [list(m) for m in load_games(settings)["moves"]]


def report(source: str, conn: Connection | None = None, settings: GamesSettings | None = None):
    """The piece-by-move report for one source."""
    settings = settings or GamesSettings.from_config()
    moves = settings.plies // 2
    if source == "games":
        result = piece_by_move(source, game_lines(settings), moves)
        result.description = (
            f"The first {result.lines:,} rated games of {settings.month} on Lichess, all speeds."
        )
        return result
    if source == "book":
        if conn is None:
            raise ValueError("The book source needs a database connection")
        result = piece_by_move(source, book_lines(conn), moves)
        result.description = (
            f"{result.lines:,} opening lines from the bank. Book theory, not play: each named "
            "line counts once, however often it is played."
        )
        return result
    raise ValueError(f"Unknown source {source!r}: use one of {SOURCES}")
