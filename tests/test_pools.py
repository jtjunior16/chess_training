"""Checkmate-only mate puzzles never reach the main game (specs/mate_mode_spec.md §5).

Two code paths must each keep them out: the batch analysis (`analysis.pending`) and the game
(`game.playable_ids`, `game.is_playable`), the second even if the position somehow has scores.
"""

from __future__ import annotations

from sqlalchemy import insert, select

from chess_training.analysis import pending, progress, terminal_positions
from chess_training.db import position_moves, position_sources, positions
from chess_training.game import is_playable, playable_ids
from chess_training.pools import in_main_game, new_puzzles_in_main_game

VERSION = "test-engine-pools"
# Legal positions no importer produces (a lone pawn race), each with a unique key.
FENS = {
    "mate-only": "4k3/8/8/8/8/8/1P6/4K3 w - -",
    "bank puzzle": "4k3/8/8/8/8/8/2P5/4K3 w - -",
    "both": "4k3/8/8/8/8/8/3P4/4K3 w - -",
    "no source": "4k3/8/8/8/8/8/5P2/4K3 w - -",
}


def add(conn, name, *sources):
    pid = conn.execute(
        insert(positions)
        .values(fen=FENS[name] + " 0 40", fen_key=FENS[name], side_to_move="w", phase="endgame")
        .returning(positions.c.id)
    ).scalar_one()
    for i, source in enumerate(sources):
        values = {
            "position_id": pid,
            "source": source,
            "source_ref": f"test-only pools {name} {i}",
            "fullmove_number": 40,
            "moves_to_position": ["Kd8"],
        }
        if source == "mate_puzzle":
            values |= {"puzzle_solution": ["b2b4"], "mate_in": 1}  # shape only, not a real mate
        conn.execute(insert(position_sources).values(values))
    return pid


def score(conn, pid):
    conn.execute(
        insert(position_moves).values(
            position_id=pid, uci="e1d2", san="Kd2", score_cp=500, depth=18, engine_version=VERSION
        )
    )


def ids_in_main_game(conn, include=None):
    return set(conn.execute(select(positions.c.id).where(in_main_game(include))).scalars())


def setup(conn):
    return {
        "mate-only": add(conn, "mate-only", "mate_puzzle"),
        "bank puzzle": add(conn, "bank puzzle", "puzzle"),
        "both": add(conn, "both", "puzzle", "mate_puzzle"),
        "no source": add(conn, "no source"),
    }


def test_only_checkmate_only_positions_are_left_out(conn):
    pids = setup(conn)
    main = ids_in_main_game(conn, include=False)
    assert pids["mate-only"] not in main
    assert {pids["bank puzzle"], pids["both"], pids["no source"]} <= main


def test_the_config_switch_lets_them_in(conn):
    pids = setup(conn)
    assert pids["mate-only"] in ids_in_main_game(conn, include=True)


def test_the_switch_is_off_in_config():
    assert new_puzzles_in_main_game() is False


def test_analysis_never_queues_a_checkmate_only_position(conn):
    pids = setup(conn)
    queued = {p for p, _ in pending(conn, VERSION)}
    assert pids["mate-only"] not in queued
    assert {pids["bank puzzle"], pids["both"]} <= queued
    assert pids["mate-only"] not in terminal_positions(conn)


def test_game_never_serves_one_even_with_scores(conn):
    pids = setup(conn)
    for pid in pids.values():
        score(conn, pid)
    served = set(playable_ids(conn, VERSION))
    assert pids["mate-only"] not in served
    assert not is_playable(conn, pids["mate-only"], VERSION)
    assert {pids["bank puzzle"], pids["both"]} <= served
    assert is_playable(conn, pids["both"], VERSION)


def test_progress_counts_only_main_game_positions(conn):
    """Without the filter, ~26k never-analysed mate puzzles would leave the run 'unfinished'."""
    before = progress(conn, VERSION, 0, stopped=False)
    add(conn, "mate-only", "mate_puzzle")
    assert progress(conn, VERSION, 0, stopped=False) == before
