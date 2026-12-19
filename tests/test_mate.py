"""Checkmate mode (specs/mate_mode_spec.md): judging, promotion, levels and picking puzzles."""

from __future__ import annotations

import random

import chess
import pytest
from sqlalchemy import insert

from chess_training.db import position_sources, positions
from chess_training.mate import (
    LEVELS,
    Puzzle,
    choose_level,
    judge,
    level_label,
    level_of,
    line_text,
    load_puzzle,
    parse_levels,
    pick_puzzle,
    promotion_for,
    puzzle_payload,
)

# Mate in 2: 1. Re8+ Rxe8 (forced) 2. Rxe8#.
M2_FEN = "2r3k1/5ppp/8/8/8/8/4RPPP/4R1K1 w - - 0 1"
M2_SOLUTION = ("e2e8", "c8e8", "e1e8")
# Mate in 1 with two mates: the solution is Rd8#, and Re8# is just as good.
M1_FEN = "k7/pp6/8/8/8/8/8/3RR1K1 w - - 0 1"
# Mate in 1 that needs an underpromotion: f8=N# (f8=Q is not even check).
UNDER_FEN = "6nb/5Ppk/6pp/8/8/8/8/2K5 w - - 0 1"


def puzzle(fen=M2_FEN, solution=M2_SOLUTION, **kw) -> Puzzle:
    return Puzzle(
        id=kw.get("id", 1),
        position_id=kw.get("position_id", 1),
        fen=fen,
        mate_in=(len(solution) + 1) // 2,
        solution=tuple(solution),
        last_move_san=kw.get("last_move_san", "Kh8"),
    )


# ---------------------------------------------------------------- levels


@pytest.mark.parametrize(("mate_in", "level"), [(1, 1), (4, 4), (5, 5), (6, 5), (10, 5)])
def test_level_of_puts_every_long_mate_in_5_plus(mate_in, level):
    assert level_of(mate_in) == level


def test_level_labels():
    assert [level_label(lv) for lv in LEVELS] == [
        "Mate in 1",
        "Mate in 2",
        "Mate in 3",
        "Mate in 4",
        "Mate in 5+",
    ]


def test_parse_levels_sorts_dedupes_and_rejects_bad_sets():
    assert parse_levels([5, 1, 1]) == [1, 5]
    with pytest.raises(ValueError):
        parse_levels([])
    with pytest.raises(ValueError):
        parse_levels([6])


def test_choose_level_only_picks_selected_levels_that_have_puzzles():
    counts = {1: 10, 2: 0, 3: 5, 4: 0, 5: 2}
    rng = random.Random(1)
    picks = {choose_level(counts, [2, 3, 5], rng) for _ in range(200)}
    assert picks == {3, 5}  # 2 is empty, 1 isn't selected


def test_choose_level_gives_equal_shares():
    rng = random.Random(2)
    picks = [choose_level({1: 1000, 4: 3}, [1, 4], rng) for _ in range(2000)]
    assert 0.45 < picks.count(4) / len(picks) < 0.55  # by level, not by puzzle count


def test_choose_level_with_no_puzzles_is_a_lookup_error():
    with pytest.raises(LookupError):
        choose_level({1: 0, 2: 0}, [1, 2], random.Random(0))


# ---------------------------------------------------------------- judging (§3)


def test_correct_first_move_gets_the_defenders_reply():
    r = judge(puzzle(), [], "e2e8")
    assert r["status"] == "correct"
    assert r["move"]["san"] == "Re8+"
    assert r["reply"] == {"uci": "c8e8", "san": "Rxe8"}
    assert r["moves_left"] == 1
    board = chess.Board(r["fen"])
    assert board.turn == chess.WHITE and board.piece_at(chess.E8).symbol() == "r"
    assert "e8" in r["dests"]["e1"]
    assert r["moves_played"] == "1. Re8+ Rxe8"


def test_finishing_the_line_solves_the_puzzle():
    r = judge(puzzle(), ["e2e8", "c8e8"], "e1e8")
    assert r["status"] == "solved"
    assert r["moves_left"] == 0 and r["reply"] is None
    assert chess.Board(r["fen"]).is_checkmate()
    assert r["moves_played"] == "1. Re8+ Rxe8 2. Rxe8#"


def test_any_other_mate_is_accepted():
    p = puzzle(M1_FEN, ("d1d8",))
    assert judge(p, [], "d1d8")["status"] == "solved"
    r = judge(p, [], "e1e8")
    assert r["status"] == "solved" and r["move"]["san"] == "Re8#"


def test_wrong_move_fails_and_shows_the_solution():
    r = judge(puzzle(), [], "h2h3")
    assert r["status"] == "failed"
    assert r["expected"] == {"uci": "e2e8", "san": "Re8+"}
    assert [m["san"] for m in r["solution"]] == ["Re8+", "Rxe8", "Rxe8#"]
    assert r["solution_text"] == "1. Re8+ Rxe8 2. Rxe8#"
    assert r["fen"] == chess.Board(M2_FEN).fen()  # the board before the wrong move


def test_wrong_second_move_fails():
    r = judge(puzzle(), ["e2e8", "c8e8"], "h2h3")
    assert r["status"] == "failed" and r["expected"]["san"] == "Rxe8#"


@pytest.mark.parametrize(
    "moves_so_far",
    [
        ["e2e8"],  # stops before the defender's reply
        ["h2h3", "h7h6"],  # not the solution
        ["e2e8", "c8e8", "e1e8", "x"],  # past the end
    ],
)
def test_bad_moves_so_far_is_rejected(moves_so_far):
    with pytest.raises(ValueError):
        judge(puzzle(), moves_so_far, "e1e8")


@pytest.mark.parametrize("move", ["zz", "e2e9", "a1a2"])
def test_malformed_or_illegal_move_is_rejected(move):
    with pytest.raises(ValueError):
        judge(puzzle(), [], move)


# ---------------------------------------------------------------- promotion placeholder


def test_promotion_takes_the_solutions_piece_on_the_same_squares():
    solution = chess.Move.from_uci("f7f8n")
    assert promotion_for(chess.Move.from_uci("f7f8"), solution).promotion == chess.KNIGHT


def test_promotion_elsewhere_is_a_queen():
    solution = chess.Move.from_uci("f7f8n")
    assert promotion_for(chess.Move.from_uci("e7e8"), solution).promotion == chess.QUEEN
    assert promotion_for(chess.Move.from_uci("f7f8"), None).promotion == chess.QUEEN


def test_an_explicit_piece_is_kept():
    solution = chess.Move.from_uci("f7f8n")
    assert promotion_for(chess.Move.from_uci("f7f8r"), solution).promotion == chess.ROOK


def test_underpromotion_mate_is_solved_from_a_plain_move():
    r = judge(puzzle(UNDER_FEN, ("f7f8n",)), [], "f7f8")
    assert r["status"] == "solved" and r["move"]["san"] == "f8=N#"


# ---------------------------------------------------------------- display


def test_line_text_numbers_moves_from_black():
    fen = "6k1/8/8/8/8/8/5PPP/3r2K1 b - - 0 30"
    assert line_text(fen, ["d1d2", "h2h3"]) == "30... Rd2 31. h3"


def test_payload_never_includes_the_solution():
    body = puzzle_payload(puzzle())
    assert body["mate_in"] == 2 and body["level_label"] == "Mate in 2"
    assert body["turn"] == "white" and body["last_move_san"] == "Kh8"
    assert "solution" not in body and "e8" in body["dests"]["e2"]


# ---------------------------------------------------------------- database


def add_puzzle(conn, key, fen, solution, *, source="mate_puzzle"):
    """A made-up puzzle (fen_key and source_ref can't clash with the real bank)."""
    pid = conn.execute(
        insert(positions)
        .values(fen=fen, fen_key=key, side_to_move=fen.split()[1], phase="endgame")
        .returning(positions.c.id)
    ).scalar_one()
    return conn.execute(
        insert(position_sources)
        .values(
            position_id=pid,
            source=source,
            source_ref=f"mate-test-{key}",
            fullmove_number=1,
            moves_to_position=["Kh8"],
            puzzle_solution=list(solution),
            mate_in=(len(solution) + 1) // 2,
        )
        .returning(position_sources.c.id)
    ).scalar_one()


def test_load_puzzle_reads_the_stored_solution(conn):
    sid = add_puzzle(conn, "mate-test-m2", M2_FEN, M2_SOLUTION)
    p = load_puzzle(conn, sid)
    assert p.solution == M2_SOLUTION and p.mate_in == 2 and p.fen == M2_FEN
    assert p.last_move_san == "Kh8"
    assert load_puzzle(conn, 10**12) is None


def test_load_puzzle_ignores_sources_without_mate_in(conn):
    pid = conn.execute(
        insert(positions)
        .values(fen=M1_FEN, fen_key="mate-test-plain", side_to_move="w", phase="endgame")
        .returning(positions.c.id)
    ).scalar_one()
    sid = conn.execute(
        insert(position_sources)
        .values(
            position_id=pid,
            source="puzzle",
            source_ref="mate-test-plain",
            fullmove_number=1,
            moves_to_position=["Kh8"],
        )
        .returning(position_sources.c.id)
    ).scalar_one()
    assert load_puzzle(conn, sid) is None


def test_pick_puzzle_serves_only_the_selected_level(conn):
    # Level 5+ holds a mate in 7 too. The real bank may hold more puzzles, so only check that
    # every pick has the right length.
    add_puzzle(conn, "mate-test-m1", M1_FEN, ("d1d8",))
    add_puzzle(conn, "mate-test-m7", M2_FEN, ["e2e8"] * 13)  # only the length matters here
    rng = random.Random(3)
    for _ in range(20):
        p = load_puzzle(conn, pick_puzzle(conn, [5], rng))
        assert p.mate_in >= 5
    for _ in range(20):
        p = load_puzzle(conn, pick_puzzle(conn, [1], rng))
        assert p.mate_in == 1
