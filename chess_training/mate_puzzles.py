"""Mate puzzles for checkmate mode (specs/mate_mode_spec.md §4, §5).

Reads the mate puzzles (Lichess tags mateIn1 to mateIn5) from the pinned puzzle dump, checks each
solution line, and stores it in position_sources.puzzle_solution with its mate_in (migration 0005).

How a line is read (§4): the first move in the dump's `Moves` is the opponent's move. The puzzle
starts after it, and the remaining 2N - 1 moves alternate player, defender, player…, the last one
giving checkmate. The level is the tag (mateIn5 means 5 or more); the exact N is the line's length.

Commands:
    uv run --env-file .env python -m chess_training.mate_puzzles backfill
        Fill the solution lines of the mate puzzles already in the bank, matched by Lichess puzzle
        id (source_ref). Running it twice changes nothing.
"""

from __future__ import annotations

import argparse
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field

import chess
import pandas as pd
from sqlalchemy import Connection, select, update

from chess_training.db import get_engine, position_sources, positions
from chess_training.fen import fen_key
from chess_training.puzzles import puzzles_path, read_chunks

# Lichess tag -> level. mateIn5 means "mate in 5 or more", so level 5 is 5+ (spec §2).
MATE_TAGS = {f"mateIn{n}": n for n in range(1, 6)}
LEVELS = (1, 2, 3, 4, 5)
TOP_LEVEL = LEVELS[-1]


class InvalidSolution(ValueError):
    """A dump row whose moves don't make a valid mate puzzle."""


@dataclass(frozen=True)
class MateLine:
    board: chess.Board  # the puzzle position, after the opponent's first move
    opponent_san: str  # that first move, shown as the last move played
    solution: list[str]  # UCI moves after it: player, defender, player…
    mate_in: int

    @property
    def fen_key(self) -> str:
        return fen_key(self.board)


def level_of(mate_in: int) -> int:
    """The level a mate in N belongs to: N itself, or the top level (5+) for longer mates."""
    return min(mate_in, TOP_LEVEL)


def mate_tag(themes: Iterable[str] | str | None) -> int | None:
    """The level from a puzzle's Lichess themes, or None if it has no mateIn tag."""
    if themes is None or (not isinstance(themes, str) and not list(themes)):
        return None
    tags = themes.split() if isinstance(themes, str) else themes
    levels = {MATE_TAGS[t] for t in tags if t in MATE_TAGS}
    if len(levels) > 1:
        raise InvalidSolution(f"several mateIn tags: {sorted(levels)}")
    return levels.pop() if levels else None


def parse_line(fen: str, moves: str, tag: int) -> MateLine:
    """Check a dump row's moves and return its mate line.

    Every move must be legal, the line must end in checkmate after the player's move, and its
    length must match the tag (exactly N for mateIn1-4, at least 5 for mateIn5).
    """
    ucis = moves.split()
    if len(ucis) < 2 or len(ucis) % 2:
        raise InvalidSolution(f"{len(ucis)} moves: expected the opponent's move plus 2N - 1")
    board = chess.Board(fen)
    start = None
    opponent_san = ""
    for i, uci in enumerate(ucis):
        move = chess.Move.from_uci(uci)
        if move not in board.legal_moves:
            raise InvalidSolution(f"move {i + 1} ({uci}) is illegal")
        if i == 0:
            opponent_san = board.san(move)
        board.push(move)
        if i == 0:
            start = board.copy()
        elif board.is_checkmate() and i < len(ucis) - 1:
            raise InvalidSolution(f"checkmate at move {i + 1}, before the line ends")
    if not board.is_checkmate():
        raise InvalidSolution("the line doesn't end in checkmate")
    mate_in = len(ucis) // 2
    if (tag < TOP_LEVEL and mate_in != tag) or (tag == TOP_LEVEL and mate_in < TOP_LEVEL):
        raise InvalidSolution(f"tagged mateIn{tag} but the line is a mate in {mate_in}")
    return MateLine(start, opponent_san, ucis[1:], mate_in)


def mate_rows(chunks: Iterable[pd.DataFrame], ids: set[str] | None = None) -> pd.DataFrame:
    """The dump rows with a mateIn tag (only those in `ids`, if given), sorted by PuzzleId."""
    kept = []
    for c in chunks:
        themes = c["Themes"].fillna("")
        mask = themes.str.contains(r"\bmateIn[1-5]\b", regex=True)
        if ids is not None:
            mask &= c["PuzzleId"].isin(ids)
        kept.append(c[mask])
    df = pd.concat(kept, ignore_index=True) if kept else pd.DataFrame()
    return df.sort_values("PuzzleId", kind="stable").reset_index(drop=True) if len(df) else df


# ---------------------------------------------------------------- backfill


def bank_mate_puzzles(conn: Connection) -> list[tuple]:
    """(source row id, puzzle id, themes, fen_key, stored solution, stored mate_in) for each
    puzzle source in the bank with a mateIn tag."""
    rows = conn.execute(
        select(
            position_sources.c.id,
            position_sources.c.source_ref,
            position_sources.c.puzzle_themes,
            positions.c.fen_key,
            position_sources.c.puzzle_solution,
            position_sources.c.mate_in,
        )
        .join(positions, positions.c.id == position_sources.c.position_id)
        .where(position_sources.c.source == "puzzle")
        .order_by(position_sources.c.source_ref)
    ).all()
    return [r for r in rows if mate_tag(r.puzzle_themes) is not None]


@dataclass
class BackfillResult:
    counts: Counter = field(default_factory=Counter)
    problems: list[str] = field(default_factory=list)


def backfill(conn: Connection, dump: pd.DataFrame) -> BackfillResult:
    """Fill puzzle_solution and mate_in for the bank's mate puzzles from `dump` (the mate rows
    for their ids). Returns counts by outcome and the puzzles that couldn't be filled."""
    result = BackfillResult()
    counts, problems = result.counts, result.problems
    by_id = dump.set_index("PuzzleId") if len(dump) else None
    for r in bank_mate_puzzles(conn):
        counts["mate puzzles in the bank"] += 1
        if by_id is None or r.source_ref not in by_id.index:
            counts["missing from the dump"] += 1
            problems.append(f"{r.source_ref}: not in the dump")
            continue
        row = by_id.loc[r.source_ref]
        try:
            line = parse_line(row["FEN"], row["Moves"], mate_tag(r.puzzle_themes))
        except InvalidSolution as e:
            counts["invalid line, skipped"] += 1
            problems.append(f"{r.source_ref}: {e}")
            continue
        if line.fen_key != r.fen_key:
            counts["position differs from the bank, skipped"] += 1
            problems.append(f"{r.source_ref}: the dump's position differs from the bank's")
            continue
        if r.puzzle_solution == line.solution and r.mate_in == line.mate_in:
            counts["already filled"] += 1
            continue
        conn.execute(
            update(position_sources)
            .where(position_sources.c.id == r.id)
            .values(puzzle_solution=line.solution, mate_in=line.mate_in)
        )
        counts["filled"] += 1
        counts[f"filled: level {level_of(line.mate_in)}"] += 1
    return result


def backfill_report(result: BackfillResult) -> str:
    counts = result.counts
    order = [
        "mate puzzles in the bank",
        "filled",
        *(f"filled: level {n}" for n in LEVELS),
        "already filled",
        "missing from the dump",
        "invalid line, skipped",
        "position differs from the bank, skipped",
    ]
    lines = [f"{k}: {counts[k]:,}" for k in order if counts[k] or k in order[:2]]
    if result.problems:
        lines += ["", "Problems (FLAG):", *(f"  {p}" for p in result.problems)]
    return "\n".join(lines).replace("level 5:", "level 5+:")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("backfill", help="fill solution lines for the bank's mate puzzles")
    args = parser.parse_args()

    path = puzzles_path()
    if not path.exists():
        raise SystemExit(f"Missing {path}. Run: uv run python scripts/get_puzzles.py")
    if args.command == "backfill":
        with get_engine().begin() as conn:
            ids = {r.source_ref for r in bank_mate_puzzles(conn)}
            result = backfill(conn, mate_rows(read_chunks(path), ids))
        print(backfill_report(result))


if __name__ == "__main__":
    main()
