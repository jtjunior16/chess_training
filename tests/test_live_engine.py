"""Live engine analysis after a move (specs/analysis_spec.md)."""

from __future__ import annotations

import chess
import chess.engine
import pytest
from fastapi.testclient import TestClient

from chess_training import app as app_module
from chess_training.app import app
from chess_training.live_engine import (
    BadRequest,
    EngineMissing,
    LiveEngine,
    LiveSettings,
    analyse_position,
)

MATE_FEN = "6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1"  # White to move, Rd8 mates
PROMO_FEN = "8/P5k1/8/8/8/8/6K1/8 w - - 0 1"  # White pawn on a7
SETTINGS = LiveSettings(depth=10, lines=3, max_plies=4, max_seconds=3, threads=1, hash_mb=16)


class FakeEngine:
    """Answers with a fixed score (from White's side) and the first legal moves as the line."""

    def __init__(self, cp_white=150, mate_white=None):
        self.cp, self.mate = cp_white, mate_white
        self.settings = SETTINGS
        self.boards: list[str] = []

    def analyse(self, board):
        self.boards.append(board.fen())
        b, pv = board.copy(), []
        for _ in range(6):
            moves = list(b.legal_moves)
            if not moves:
                break
            pv.append(moves[0])
            b.push(moves[0])
        score = chess.engine.Mate(self.mate) if self.mate else chess.engine.Cp(self.cp)
        info = {"score": chess.engine.PovScore(score, chess.WHITE), "pv": pv, "depth": 18}
        return [info, info]


def test_your_move_is_played_before_the_analysis():
    eng = FakeEngine()
    r = analyse_position(eng, MATE_FEN, "d1d7", "white", 10)
    assert r["played"] == {"uci": "d1d7", "san": "Rd7"}
    assert eng.boards == [chess.Board("6k1/3R1ppp/8/8/8/8/5PPP/6K1 b - - 1 1").fen()]
    assert r["turn"] == "black" and r["depth"] == 18 and len(r["lines"]) == 2


def test_scores_read_from_the_players_side():
    """Placeholder (open question "which way scores read"): + is good for the player."""
    white = analyse_position(FakeEngine(cp_white=150), MATE_FEN, None, "white", 10)
    black = analyse_position(FakeEngine(cp_white=150), MATE_FEN, None, "black", 10)
    assert white["lines"][0]["score_cp"] == 150
    assert black["lines"][0]["score_cp"] == -150


def test_mate_scores_read_from_the_players_side():
    r = analyse_position(FakeEngine(mate_white=2), MATE_FEN, None, "black", 10)
    assert r["lines"][0]["score_mate"] == -2 and r["lines"][0]["score_cp"] is None


def test_lines_are_cut_to_max_plies_and_carry_san_and_fens():
    r = analyse_position(FakeEngine(), MATE_FEN, None, "white", 3)
    moves = r["lines"][0]["moves"]
    assert len(moves) == 3
    board = chess.Board(MATE_FEN)
    for m in moves:
        assert board.san(chess.Move.from_uci(m["uci"])) == m["san"]
        board.push_uci(m["uci"])
        assert board.fen() == m["fen"]


def test_a_finished_position_is_not_sent_to_the_engine():
    eng = FakeEngine()
    r = analyse_position(eng, MATE_FEN, "d1d8", "white", 10)
    assert r["game_over"] == "Checkmate" and r["lines"] == [] and eng.boards == []
    assert r["depth"] is None and r["dests"] == {}


def test_an_explored_pawn_move_to_the_last_rank_becomes_a_queen():
    r = analyse_position(FakeEngine(), PROMO_FEN, "a7a8", "white", 10)
    assert r["played"]["uci"] == "a7a8q" and r["played"]["san"].startswith("a8=Q")


def test_dests_are_the_legal_moves_of_the_analysed_position():
    r = analyse_position(FakeEngine(), chess.STARTING_FEN, "e2e4", "white", 10)
    assert sorted(r["dests"]["g8"]) == ["f6", "h6"] and "e2" not in r["dests"]


@pytest.mark.parametrize(
    ("fen", "move", "pov"),
    [
        ("not a fen", None, "white"),
        ("8/8/8/8/8/8/8/8 w - - 0 1", None, "white"),  # no kings: not a legal position
        (MATE_FEN, "d1d9", "white"),  # not a move
        (MATE_FEN, "d1e2", "white"),  # illegal
        (MATE_FEN, None, "green"),
    ],
)
def test_bad_requests_are_refused(fen, move, pov):
    with pytest.raises(BadRequest):
        analyse_position(FakeEngine(), fen, move, pov, 10)


# ---------------------------------------------------------------- the endpoint


@pytest.fixture
def fake_engine():
    eng = FakeEngine()
    app.dependency_overrides[app_module.get_live_engine] = lambda: eng
    try:
        yield eng
    finally:
        app.dependency_overrides.pop(app_module.get_live_engine, None)


def test_analyse_endpoint_replies_with_lines(fake_engine):
    res = TestClient(app).post(
        "/api/analyse", json={"fen": chess.STARTING_FEN, "move": "e2e4", "pov": "white"}
    )
    assert res.status_code == 200
    body = res.json()
    assert body["played"]["san"] == "e4" and len(body["lines"][0]["moves"]) == 4  # max_plies


def test_analyse_endpoint_refuses_a_bad_move_with_400(fake_engine):
    res = TestClient(app).post(
        "/api/analyse", json={"fen": MATE_FEN, "move": "d1e2", "pov": "white"}
    )
    assert res.status_code == 400 and "Illegal" in res.json()["detail"]


def test_analyse_endpoint_says_how_to_get_a_missing_stockfish():
    class Missing(FakeEngine):
        def analyse(self, board):
            raise EngineMissing("Stockfish not found. Run: uv run python scripts/get_stockfish.py")

    app.dependency_overrides[app_module.get_live_engine] = lambda: Missing()
    try:
        res = TestClient(app).post("/api/analyse", json={"fen": MATE_FEN, "pov": "white"})
    finally:
        app.dependency_overrides.pop(app_module.get_live_engine, None)
    assert res.status_code == 503 and "get_stockfish.py" in res.json()["detail"]


def test_the_page_has_a_hidden_analyze_button_and_panel():
    html = TestClient(app).get("/").text
    board_col = html[html.index('class="board-col"') : html.index('class="side"')]
    assert '<button id="analyze" type="button" hidden>' in board_col
    assert 'id="analysis"' in html


# ---------------------------------------------------------------- the real engine


@pytest.fixture
def live(require_stockfish):
    eng = LiveEngine(SETTINGS)
    yield eng
    eng.close()


def test_real_stockfish_finds_the_mate_in_one(live):
    r = analyse_position(live, MATE_FEN, None, "white", 4)
    assert len(r["lines"]) == 3
    assert r["lines"][0]["moves"][0]["san"] == "Rd8#" and r["lines"][0]["score_mate"] == 1


def test_real_stockfish_restarts_once_if_it_died(live):
    live.analyse(chess.Board())
    live._engine.quit()  # simulate a crash between requests
    assert len(live.analyse(chess.Board(MATE_FEN))) == 3
