"""Mate puzzles for checkmate mode (specs/mate_mode_spec.md §4, §5), on synthetic data."""

from __future__ import annotations

import pandas as pd
import pytest
from sqlalchemy import insert, select

from chess_training.db import position_sources, positions
from chess_training.mate_puzzles import (
    InvalidSolution,
    backfill,
    backfill_report,
    level_of,
    mate_rows,
    mate_tag,
    parse_line,
)

# Back-rank mate in 1: after the opponent's Kh8, Ra8#.
M1_FEN, M1_MOVES = "6k1/5ppp/8/8/8/8/5PPP/R5K1 b - - 0 1", "g8h8 a1a8"
# Two-rook ladder, mate in 2: after Kg8, Rb7 Kh8 Ra8#.
M2_FEN, M2_MOVES = "7k/8/8/8/8/8/R7/1R4K1 b - - 0 1", "h8g8 b1b7 g8h8 a2a8"
REF = "test-only mate"


def dump(*rows) -> pd.DataFrame:
    """Dump rows: (PuzzleId, FEN, Moves, Themes)."""
    return pd.DataFrame(
        [{"PuzzleId": p, "FEN": f, "Moves": m, "Themes": t, "Rating": 1000} for p, f, m, t in rows]
    )


def test_mate_in_1_line():
    line = parse_line(M1_FEN, M1_MOVES, 1)
    assert line.mate_in == 1
    assert line.solution == ["a1a8"]
    assert line.opponent_san == "Kh8"
    assert line.fen_key == "7k/5ppp/8/8/8/8/5PPP/R5K1 w - -"


def test_mate_in_2_line_keeps_the_defenders_reply():
    line = parse_line(M2_FEN, M2_MOVES, 2)
    assert line.mate_in == 2
    assert line.solution == ["b1b7", "g8h8", "a2a8"]


@pytest.mark.parametrize(
    ("fen", "moves", "tag", "why"),
    [
        (M1_FEN, "g8h8 a1a7", 1, "doesn't end in checkmate"),
        (M1_FEN, "g8h8 a1h8", 1, "illegal"),
        (M1_FEN, "g8h8", 1, "expected"),  # no player move at all
        (M2_FEN, M2_MOVES, 1, "tagged mateIn1"),
        (M2_FEN, M2_MOVES, 5, "tagged mateIn5"),  # 5+ needs at least 5 moves
    ],
)
def test_bad_lines_are_rejected(fen, moves, tag, why):
    with pytest.raises(InvalidSolution, match=why):
        parse_line(fen, moves, tag)


@pytest.mark.parametrize(
    ("themes", "level"),
    [
        ("mateIn2 short middlegame", 2),
        (["mate", "mateIn5", "long"], 5),
        ("fork short", None),
        ("", None),
        (None, None),
        ([], None),
    ],
)
def test_mate_tag(themes, level):
    assert mate_tag(themes) == level


def test_several_mate_tags_are_an_error():
    with pytest.raises(InvalidSolution):
        mate_tag("mateIn1 mateIn2")


@pytest.mark.parametrize(("mate_in", "level"), [(1, 1), (4, 4), (5, 5), (7, 5), (10, 5)])
def test_long_mates_share_the_top_level(mate_in, level):
    assert level_of(mate_in) == level


def test_mate_rows_keeps_only_mates_and_the_given_ids():
    df = dump(
        ("b", M2_FEN, M2_MOVES, "mateIn2 short"),
        ("a", M1_FEN, M1_MOVES, "mateIn1 oneMove"),
        ("c", M1_FEN, M1_MOVES, "fork short"),
        ("d", M1_FEN, M1_MOVES, "mateIn10"),  # not a Lichess tag
    )
    assert mate_rows([df])["PuzzleId"].tolist() == ["a", "b"]
    assert mate_rows([df], {"b", "c"})["PuzzleId"].tolist() == ["b"]


# ---------------------------------------------------------------- backfill (database)


def add_puzzle(conn, fen_key, ref=REF, themes=("mateIn2", "short")):
    pid = conn.execute(
        insert(positions)
        .values(fen=fen_key + " 0 1", fen_key=fen_key, side_to_move="w", phase="endgame")
        .returning(positions.c.id)
    ).scalar_one()
    return conn.execute(
        insert(position_sources)
        .values(
            position_id=pid,
            source="puzzle",
            source_ref=ref,
            fullmove_number=1,
            moves_to_position=["Kg8"],
            puzzle_themes=list(themes),
        )
        .returning(position_sources.c.id)
    ).scalar_one()


def stored(conn, source_id):
    return conn.execute(
        select(position_sources.c.puzzle_solution, position_sources.c.mate_in).where(
            position_sources.c.id == source_id
        )
    ).one()


def test_backfill_fills_the_line_and_is_idempotent(conn):
    sid = add_puzzle(conn, parse_line(M2_FEN, M2_MOVES, 2).fen_key)
    rows = dump((REF, M2_FEN, M2_MOVES, "mateIn2 short"))

    first = backfill(conn, rows)
    assert tuple(stored(conn, sid)) == (["b1b7", "g8h8", "a2a8"], 2)
    assert first.counts["filled"] >= 1
    assert "filled" in backfill_report(first)

    second = backfill(conn, rows)
    assert second.counts["filled"] == 0
    assert second.counts["already filled"] >= 1
    assert tuple(stored(conn, sid)) == (["b1b7", "g8h8", "a2a8"], 2)


def test_backfill_skips_and_reports_problems(conn):
    m2_key = parse_line(M2_FEN, M2_MOVES, 2).fen_key
    missing = add_puzzle(conn, "8/8/8/8/8/8/8/K6k w - -", ref=REF + " missing")
    wrong_board = add_puzzle(conn, m2_key, ref=REF + " other board")
    invalid = add_puzzle(conn, "8/8/8/8/8/8/8/K5k1 w - -", ref=REF + " invalid")
    result = backfill(
        conn,
        dump(
            (REF + " other board", M1_FEN, M1_MOVES, "mateIn2"),  # bank says mate in 2
            (REF + " invalid", M1_FEN, "g8h8 a1a7", "mateIn1"),
        ),
    )
    for sid in (missing, wrong_board, invalid):
        assert tuple(stored(conn, sid)) == (None, None)
    problems = "\n".join(result.problems)
    assert f"{REF} missing: not in the dump" in problems
    assert f"{REF} other board: tagged mateIn2" in problems
    assert f"{REF} invalid:" in problems
    assert "Problems (FLAG)" in backfill_report(result)


def test_backfill_skips_a_line_whose_position_differs(conn):
    sid = add_puzzle(conn, "8/8/8/8/8/8/8/K6k w - -", themes=("mateIn1",))
    result = backfill(conn, dump((REF, M1_FEN, M1_MOVES, "mateIn1")))
    assert tuple(stored(conn, sid)) == (None, None)
    assert any("differs" in p for p in result.problems)
