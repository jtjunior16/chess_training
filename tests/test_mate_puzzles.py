"""Mate puzzles for checkmate mode (specs/mate_mode_spec.md §4, §5), on synthetic data."""

from __future__ import annotations

from collections import Counter

import chess
import pandas as pd
import pytest
from sqlalchemy import insert, select

from chess_training.db import position_sources, positions
from chess_training.mate_puzzles import (
    ImportSettings,
    InvalidSolution,
    backfill,
    backfill_report,
    choose,
    import_candidates,
    import_report,
    level_of,
    mate_rows,
    mate_tag,
    parse_line,
    write_mate_puzzles,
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


# ---------------------------------------------------------------- import (checkmate mode only)


def m1_variant(i: int) -> str:
    """Distinct back-rank mate-in-1 starts: an extra white pawn on b3..e3 or b4..e4."""
    file, rank = "bcde"[i % 4], 3 + i // 4
    board = chess.Board(M1_FEN)
    board.set_piece_at(chess.parse_square(f"{file}{rank}"), chess.Piece(chess.PAWN, chess.WHITE))
    return board.fen()


def import_dump(n_m1=8, extra=()) -> pd.DataFrame:
    rows = [(f"t{i:03d}", m1_variant(i), M1_MOVES, "mateIn1 oneMove", 200, 90) for i in range(n_m1)]
    rows += [("u000", M2_FEN, M2_MOVES, "mateIn2 short", 200, 90), *extra]
    return pd.DataFrame(
        [
            {
                "PuzzleId": p,
                "FEN": f,
                "Moves": m,
                "Themes": t,
                "NbPlays": plays,
                "Popularity": pop,
                "Rating": 900,
                "OpeningTags": pd.NA,
            }
            for p, f, m, t, plays, pop in rows
        ]
    )


def import_settings(**per_level) -> ImportSettings:
    levels = {1: 3, 2: 5, 3: 5, 4: 5, 5: None} | {int(k[1:]): v for k, v in per_level.items()}
    return ImportSettings(levels, seed=1, min_nb_plays=100, min_popularity=80, spare=2)


def test_import_settings_from_config():
    s = ImportSettings.from_config()
    assert s.per_level == {1: 5000, 2: 5000, 3: 5000, 4: 5000, 5: None}
    assert (s.min_nb_plays, s.min_popularity) == (100, 80)  # the main bank's filter


def test_candidates_apply_the_filter_skip_bank_ids_and_keep_a_capped_pool():
    df = import_dump(
        extra=[
            ("v000", M1_FEN, M1_MOVES, "mateIn1", 50, 90),  # too few plays
            ("v001", M1_FEN, M1_MOVES, "mateIn1", 200, 10),  # unpopular
            ("v002", M1_FEN, M1_MOVES, "fork", 200, 90),  # not a mate
        ]
    )
    cands = import_candidates([df], import_settings(), exclude={"t000"})
    assert cands.available == Counter({1: 7, 2: 1})
    assert len(cands.rows[cands.rows["level"] == 1]) == 3 + 2  # quota + spare
    assert "t000" not in set(cands.rows["PuzzleId"])


def test_the_draw_is_seeded_and_independent_of_chunking():
    df = import_dump()
    one = import_candidates([df], import_settings(), set())
    split = import_candidates([df.iloc[:4], df.iloc[4:]], import_settings(), set())
    again = choose(one, import_settings())
    pick = lambda c: [r.PuzzleId for r, _ in c.puzzles]  # noqa: E731
    assert pick(again) == pick(choose(split, import_settings()))
    other = ImportSettings({1: 3, 2: 5, 3: 5, 4: 5, 5: None}, 2, 100, 80, spare=2)
    assert pick(choose(import_candidates([df], other, set()), other)) != pick(again)


def test_choose_skips_invalid_lines_and_flags_a_shortfall():
    bad = [(f"w{i}", M1_FEN, "g8h8 a1a7", "mateIn1", 200, 90) for i in range(5)]
    df = import_dump(n_m1=1, extra=bad)
    settings = import_settings()
    chosen = choose(import_candidates([df], settings, set()), settings)
    assert chosen.per_level[1] == 1 and chosen.per_level[2] == 1
    assert chosen.invalid[1] >= 1
    assert any("level 1: only 1 of 3 valid" in p for p in chosen.problems)


def mate_sources(conn, refs):
    return conn.execute(
        select(
            position_sources.c.source_ref,
            position_sources.c.source,
            position_sources.c.position_id,
            position_sources.c.puzzle_solution,
            position_sources.c.mate_in,
        ).where(position_sources.c.source_ref.in_(refs))
    ).all()


def test_write_adds_mate_puzzles_links_existing_boards_and_is_idempotent(conn):
    m2_key = parse_line(M2_FEN, M2_MOVES, 2).fen_key
    existing = add_puzzle(conn, m2_key, ref=REF + " bank copy")  # the M2 board is in the bank
    existing_pid = conn.execute(
        select(position_sources.c.position_id).where(position_sources.c.id == existing)
    ).scalar_one()

    settings = import_settings(l1=2)
    chosen = choose(import_candidates([import_dump(n_m1=4)], settings, set()), settings)
    counts = write_mate_puzzles(conn, chosen)
    assert counts["sources"] == 3 and counts["new positions"] == 2
    assert counts["linked to existing positions"] == 1

    refs = [r.PuzzleId for r, _ in chosen.puzzles]
    rows = {r.source_ref: r for r in mate_sources(conn, refs)}
    assert {r.source for r in rows.values()} == {"mate_puzzle"}
    assert rows["u000"].position_id == existing_pid
    assert (rows["u000"].puzzle_solution, rows["u000"].mate_in) == (["b1b7", "g8h8", "a2a8"], 2)

    again = write_mate_puzzles(conn, chosen)
    assert again["new positions"] == 0
    assert len(mate_sources(conn, refs)) == 3
    report = import_report(
        settings, import_candidates([import_dump(n_m1=4)], settings, set()), chosen, counts
    )
    assert "1 already in the bank (linked" in report
