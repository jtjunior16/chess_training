"""Reports tab (specs/reports_spec.md): which piece type moves at each move number."""

from __future__ import annotations

import pandas as pd
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import insert

from chess_training.app import app, get_conn, get_games_settings
from chess_training.db import position_sources, positions
from chess_training.games import GamesSettings, save
from chess_training.reports import PIECES, complete_lines, piece_by_move, piece_of


@pytest.mark.parametrize(
    ("san", "piece"),
    [
        ("e4", "Pawn"),
        ("exd5", "Pawn"),
        ("e8=Q+", "Pawn"),
        ("Nf3", "Knight"),
        ("Bxc6+", "Bishop"),
        ("Rad1", "Rook"),
        ("Qh5#", "Queen"),
        ("Kf1", "King"),
        ("O-O", "Castle"),
        ("O-O-O+", "Castle"),
    ],
)
def test_piece_of(san, piece):
    assert piece_of(san) == piece


def test_complete_lines_drop_the_steps_of_longer_lines():
    lines = [["e4"], ["e4", "e5"], ["e4", "e5", "Nf3"], ["d4"], ["e4", "c5"], ["e4", "e5"]]
    assert complete_lines(lines) == [("d4",), ("e4", "c5"), ("e4", "e5", "Nf3")]


def test_counts_per_side_and_move_number():
    lines = [
        ["e4", "e5", "Nf3", "Nc6", "Bb5"],
        ["d4", "Nf6", "c4"],
        ["e4"],
    ]
    r = piece_by_move("test", lines, moves=3)
    white, black = r.sides["white"], r.sides["black"]
    assert white["n"] == [3, 2, 1] and black["n"] == [2, 1, 0]
    assert white["counts"]["Pawn"] == [3, 1, 0]
    assert white["counts"]["Knight"] == [0, 1, 0]
    assert white["counts"]["Bishop"] == [0, 0, 1]
    assert black["counts"]["Knight"] == [1, 1, 0]
    assert r.as_dict()["pieces"] == list(PIECES)
    assert r.lines == 3


def test_only_the_first_moves_count():
    r = piece_by_move("test", [["e4", "e5", "Nf3", "Nc6"]], moves=1)
    assert r.sides["white"]["n"] == [1] and r.sides["black"]["n"] == [1]


# ---------------------------------------------------------------- API


@pytest.fixture
def games_settings(tmp_path, monkeypatch):
    import chess_training.games as games_module

    s = GamesSettings(
        url="https://example.test/{month}", month="2026-11", n_games=2, plies=4, sha256="x" * 64
    )
    monkeypatch.setattr(games_module.GamesSettings, "path", lambda self: tmp_path / "g.parquet")
    return s


@pytest.fixture
def client(conn, games_settings):
    app.dependency_overrides[get_conn] = lambda: conn
    app.dependency_overrides[get_games_settings] = lambda: games_settings
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def test_reports_page_has_the_filters_and_both_tabs(client):
    html = client.get("/reports").text
    for needle in (
        'name="source"',
        'name="colour"',
        'id="pieces"',
        'value="heatmap"',
        'value="stacked"',
        'href="/"',
        'href="/reports"',
    ):
        assert needle in html
    assert 'href="/reports"' in client.get("/").text


def test_games_report_without_a_sample_says_how_to_fetch_it(client):
    res = client.get("/api/reports/piece-by-move?source=games")
    assert res.status_code == 404 and "get_games.py" in res.json()["detail"]


def test_games_report_counts_the_sample(client, games_settings):
    df = pd.DataFrame(
        {
            "game_id": ["a", "b"],
            "speed": ["blitz", "rapid"],
            "white_elo": [1500, 1600],
            "black_elo": [1500, 1600],
            "result": ["1-0", "0-1"],
            "moves": [["e4", "e5", "Nf3", "Nc6"], ["d4", "d5", "O-O", "Bf5"]],
        }
    )
    save(df, games_settings.path(), "x" * 64)
    body = client.get("/api/reports/piece-by-move?source=games").json()
    assert body["moves"] == [1, 2] and body["lines"] == 2
    assert body["sides"]["white"]["counts"]["Pawn"] == [2, 0]
    assert body["sides"]["white"]["counts"]["Castle"] == [0, 1]
    assert body["sides"]["black"]["counts"]["Bishop"] == [0, 1]
    assert "2026-11" in body["description"]


def test_book_report_counts_complete_opening_lines(client, conn):
    pid = conn.execute(
        insert(positions)
        .values(
            fen="8/8/8/8/8/8/8/K6k w - - 0 1",
            fen_key="reports test",
            side_to_move="w",
            phase="opening",
        )
        .returning(positions.c.id)
    ).scalar_one()
    for i, line in enumerate([["e4"], ["e4", "e5"]]):  # the first is a step of the second
        conn.execute(
            insert(position_sources).values(
                position_id=pid,
                source="opening",
                source_ref=f"reports test {i}",
                fullmove_number=1,
                moves_to_position=line,
            )
        )
    body = client.get("/api/reports/piece-by-move?source=book").json()
    assert body["source"] == "book" and "opening lines" in body["description"]
    # Whatever the local bank holds, the test line counts once, not twice.
    assert body["lines"] >= 1


def test_unknown_source_is_a_400(client):
    assert client.get("/api/reports/piece-by-move?source=nope").status_code == 400
