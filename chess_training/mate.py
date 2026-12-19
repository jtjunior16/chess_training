"""Checkmate mode: mate-in-N puzzles played from their stored solutions (specs/mate_mode_spec.md).

A puzzle is a `position_sources` row with `mate_in` set (source 'puzzle' or 'mate_puzzle'),
played from its position. Its `puzzle_solution` holds the moves after the opponent's first
move: player, defender, player…, and the last one mates. No engine runs while playing.

Judging is the Lichess rule (§3): each move must match the solution, except that any legal move
that gives checkmate is accepted and solves the puzzle. The defender's replies come from the
solution.

Open questions are built as placeholders (one function or config value each, flagged):
- choosing the next puzzle: `pick_puzzle`
- promotion: `promotion_for`
- after a wrong move: `judge` ends the puzzle and returns the solution
- default levels: `mate_mode.default_levels` in config.yaml (read by the app)
"""

from __future__ import annotations

import random
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

import chess
from sqlalchemy import Connection, func, select

from chess_training.db import position_sources, positions
from chess_training.game import legal_dests

LEVELS = (1, 2, 3, 4, 5)  # 5 means "mate in 5 or more" (§2)
TOP = LEVELS[-1]


def level_of(mate_in: int) -> int:
    """The level a mate in N belongs to: N itself, with every N of 5 or more in level 5+."""
    return min(mate_in, TOP)


def level_label(level: int) -> str:
    return f"Mate in {level}+" if level == TOP else f"Mate in {level}"


def parse_levels(values: Iterable[int]) -> list[int]:
    """Validated, sorted, de-duplicated levels. Raises ValueError for an unknown or empty set."""
    levels = sorted(set(values))
    if not levels:
        raise ValueError("Select at least one level")
    bad = [lv for lv in levels if lv not in LEVELS]
    if bad:
        raise ValueError(f"Unknown level(s): {bad}. Levels are {list(LEVELS)} (5 means 5+)")
    return levels


@dataclass(frozen=True)
class Puzzle:
    id: int  # position_sources.id
    position_id: int
    fen: str
    mate_in: int
    solution: tuple[str, ...]  # UCI, after the opponent's first move
    last_move_san: str | None  # the opponent's move that led here

    @property
    def level(self) -> int:
        return level_of(self.mate_in)


def _level_filter(level: int):
    col = position_sources.c.mate_in
    return col >= level if level == TOP else col == level


def load_puzzle(conn: Connection, puzzle_id: int) -> Puzzle | None:
    row = conn.execute(
        select(
            position_sources.c.id,
            position_sources.c.position_id,
            positions.c.fen,
            position_sources.c.mate_in,
            position_sources.c.puzzle_solution,
            position_sources.c.moves_to_position,
        )
        .join(positions, positions.c.id == position_sources.c.position_id)
        .where(position_sources.c.id == puzzle_id, position_sources.c.mate_in.is_not(None))
    ).first()
    if row is None:
        return None
    return Puzzle(
        id=row.id,
        position_id=row.position_id,
        fen=row.fen,
        mate_in=row.mate_in,
        solution=tuple(row.puzzle_solution),
        last_move_san=row.moves_to_position[-1] if row.moves_to_position else None,
    )


def level_counts(conn: Connection) -> dict[int, int]:
    """Puzzles per level (levels with none are 0)."""
    rows = conn.execute(
        select(position_sources.c.mate_in, func.count())
        .where(position_sources.c.mate_in.is_not(None))
        .group_by(position_sources.c.mate_in)
    ).all()
    counts = dict.fromkeys(LEVELS, 0)
    for mate_in, n in rows:
        counts[level_of(mate_in)] += n
    return counts


def choose_level(counts: dict[int, int], levels: Sequence[int], rng: random.Random) -> int:
    """One of the selected levels that has puzzles, each with an equal chance (part of the
    `pick_puzzle` placeholder). Raises LookupError if none of them has a puzzle."""
    available = [lv for lv in parse_levels(levels) if counts.get(lv, 0) > 0]
    if not available:
        raise LookupError(
            "No puzzles in the selected levels. Run: "
            "uv run --env-file .env python -m chess_training.mate_puzzles backfill"
        )
    return rng.choice(available)


def pick_puzzle(conn: Connection, levels: Sequence[int], rng: random.Random) -> int:
    """The id of the next puzzle from the selected levels.

    PLACEHOLDER (mate_mode_spec open question "How the next puzzle is chosen from the selected
    levels"): pick one of the selected levels that has puzzles at random (equal share), then a
    random puzzle in it. Raises LookupError if none of the selected levels has a puzzle.
    """
    counts = level_counts(conn)
    level = choose_level(counts, levels, rng)
    offset = rng.randrange(counts[level])
    return conn.execute(
        select(position_sources.c.id)
        .where(_level_filter(level))
        .order_by(position_sources.c.id)
        .offset(offset)
        .limit(1)
    ).scalar_one()


# ---------------------------------------------------------------- playing


def promotion_for(move: chess.Move, solution_move: chess.Move | None) -> chess.Move:
    """The piece a promotion without one becomes.

    PLACEHOLDER (mate_mode_spec open question "Promotion"): if the move has the same from and to
    squares as the solution's move, use the solution's promotion piece; otherwise a queen. So an
    underpromotion in the solution can't be missed; a promotion picker would test it.
    """
    if move.promotion is not None:
        return move
    if (
        solution_move is not None
        and solution_move.promotion is not None
        and (move.from_square, move.to_square)
        == (solution_move.from_square, solution_move.to_square)
    ):
        return chess.Move(move.from_square, move.to_square, promotion=solution_move.promotion)
    return chess.Move(move.from_square, move.to_square, promotion=chess.QUEEN)


def _needs_promotion(board: chess.Board, move: chess.Move) -> bool:
    return board.piece_type_at(move.from_square) == chess.PAWN and chess.square_rank(
        move.to_square
    ) in (0, 7)


def line_text(fen: str, ucis: Sequence[str]) -> str:
    """Moves in SAN with move numbers, e.g. "23. Qh5+ Kg8 24. Qf7#" or "23... Rd1#"."""
    board = chess.Board(fen)
    parts = []
    for i, uci in enumerate(ucis):
        move = chess.Move.from_uci(uci)
        if board.turn == chess.WHITE:
            parts.append(f"{board.fullmove_number}.")
        elif i == 0:
            parts.append(f"{board.fullmove_number}...")
        parts.append(board.san(move))
        board.push(move)
    return " ".join(parts)


def _sans(fen: str, ucis: Sequence[str]) -> list[dict]:
    board = chess.Board(fen)
    out = []
    for uci in ucis:
        move = chess.Move.from_uci(uci)
        out.append({"uci": uci, "san": board.san(move)})
        board.push(move)
    return out


def _replay(puzzle: Puzzle, moves_so_far: Sequence[str]) -> chess.Board:
    """The board after `moves_so_far`, which must be the solution's opening moves, ending
    after a defender reply. Raises ValueError otherwise."""
    n = len(moves_so_far)
    if n % 2 or n >= len(puzzle.solution):
        raise ValueError(
            f"moves_so_far must be whole player/defender pairs within the solution ({n} given)"
        )
    if tuple(moves_so_far) != puzzle.solution[:n]:
        raise ValueError("moves_so_far doesn't follow this puzzle's solution")
    board = chess.Board(puzzle.fen)
    for uci in moves_so_far:
        board.push(chess.Move.from_uci(uci))
    return board


def judge(puzzle: Puzzle, moves_so_far: Sequence[str], uci: str) -> dict:
    """Judge the player's next move by the Lichess rule (§3).

    Returns a dict with `status`:
    - "correct": the move matches the solution; `reply` is the defender's answer, already
      played in `fen`/`dests`, and the player moves next.
    - "solved": the move gives checkmate (the solution's, or any other mating move).
    - "failed": any other move. PLACEHOLDER (mate_mode_spec open question "After a wrong
      move"): the puzzle ends, and `solution` gives the whole line from the start.
    Raises ValueError for a malformed or illegal move, or a bad `moves_so_far`.
    """
    board = _replay(puzzle, moves_so_far)
    ply = len(moves_so_far)
    expected = chess.Move.from_uci(puzzle.solution[ply])
    try:
        move = chess.Move.from_uci(uci)
    except ValueError as exc:
        raise ValueError(f"Not a UCI move: {uci}") from exc
    if move.promotion is None and _needs_promotion(board, move):
        move = promotion_for(move, expected)
    if move not in board.legal_moves:
        raise ValueError(f"Illegal move in this position: {uci}")

    fen_before = board.fen()
    san = board.san(move)
    board.push(move)
    played = [*moves_so_far, move.uci()]
    base = {
        "move": {"uci": move.uci(), "san": san},
        "moves_played": line_text(puzzle.fen, played),
    }
    if board.is_checkmate():
        return {**base, "status": "solved", "fen": board.fen(), "reply": None, "moves_left": 0}
    if move != expected:
        return {
            **base,
            "status": "failed",
            "fen": fen_before,  # the board before the wrong move, to show the right one
            "expected": {"uci": expected.uci(), "san": chess.Board(fen_before).san(expected)},
            "solution": _sans(puzzle.fen, puzzle.solution),
            "solution_text": line_text(puzzle.fen, puzzle.solution),
            "reply": None,
            "moves_left": None,
        }
    # Correct and not yet mate: the defender answers from the solution.
    reply = chess.Move.from_uci(puzzle.solution[ply + 1])
    reply_san = board.san(reply)
    board.push(reply)
    return {
        **base,
        "status": "correct",
        "reply": {"uci": reply.uci(), "san": reply_san},
        "moves_played": line_text(puzzle.fen, [*played, reply.uci()]),
        "fen": board.fen(),
        "dests": legal_dests(board),
        "moves_left": (len(puzzle.solution) - ply - 2 + 1) // 2,
    }


def puzzle_payload(puzzle: Puzzle) -> dict:
    """What the page gets before the first move. Never the solution."""
    board = chess.Board(puzzle.fen)
    return {
        "id": puzzle.id,
        "fen": puzzle.fen,
        "turn": "white" if board.turn == chess.WHITE else "black",
        "mate_in": puzzle.mate_in,
        "level": puzzle.level,
        "level_label": level_label(puzzle.level),
        "last_move_san": puzzle.last_move_san,
        "dests": legal_dests(board),
    }
