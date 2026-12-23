"""The game API, playing made-up bank positions inside a rolled-back transaction."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import insert
from sqlalchemy.exc import IntegrityError, OperationalError

from chess_training import app as app_module
from chess_training.acceptance import AcceptanceSettings
from chess_training.app import GameConfig, app, get_conn, get_game_config, get_mate_config
from chess_training.db import position_moves, position_sources, positions
from chess_training.game import GameSettings

VERSION = "test-app"
CFG = GameConfig(
    acceptance=AcceptanceSettings(G=5, L=6),
    game=GameSettings(position_choice="random", max_arrows=3),
    engine_version=VERSION,
)
MATE_FEN = "6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1"  # White to move, Rd8 mates
OPENING_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"


def add_position(conn, key, fen, moves, *, phase="opening", name=None):
    """moves: (uci, san, score_cp, score_mate). Only these moves get stored scores."""
    pid = conn.execute(
        insert(positions)
        .values(
            fen=fen,
            fen_key=key,  # made up, so it can't clash with a real bank position
            side_to_move=fen.split()[1],
            phase=phase,
            opening_name=name,
        )
        .returning(positions.c.id)
    ).scalar_one()
    conn.execute(
        insert(position_sources).values(
            position_id=pid,
            source="opening",
            source_ref=f"ref-{key}",
            fullmove_number=1,
            moves_to_position=[],
        )
    )
    for uci, san, score_cp, score_mate in moves:
        conn.execute(
            insert(position_moves).values(
                position_id=pid,
                uci=uci,
                san=san,
                score_cp=score_cp,
                score_mate=score_mate,
                depth=18,
                engine_version=VERSION,
            )
        )
    return pid


@pytest.fixture
def bank(conn):
    mate_id = add_position(
        conn,
        "app-test-mate",
        MATE_FEN,
        [("d1d8", "Rd8#", None, 1), ("h2h3", "h3", 0, None), ("g1f1", "Kf1", -10, None)],
        phase="endgame",
    )
    opening_id = add_position(
        conn,
        "app-test-opening",
        OPENING_FEN,
        [
            ("e2e4", "e4", 30, None),
            ("d2d4", "d4", 28, None),
            ("g1f3", "Nf3", 25, None),
            ("c2c4", "c4", 22, None),
            ("g2g4", "g4", -120, None),
        ],
        name="Test Opening",
    )
    # A checkmate: no legal moves, so analysis stores no scores and it must never be served.
    dead_id = add_position(
        conn, "app-test-dead", "3R2k1/5ppp/8/8/8/8/5PPP/6K1 b - - 1 1", [], phase="endgame"
    )
    return {"mate": mate_id, "opening": opening_id, "dead": dead_id}


@pytest.fixture
def client(conn, bank):
    app.dependency_overrides[get_conn] = lambda: conn
    app.dependency_overrides[get_game_config] = lambda: CFG
    app.dependency_overrides[get_mate_config] = lambda: {
        "default_levels": [2],
        "auto_next_delay_ms": 700,
    }
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


@pytest.mark.parametrize("path", ["/", "/reports", "/static/app.js", "/static/app.css"])
def test_pages_and_their_files_must_be_revalidated(path):
    """A plain refresh after an update must not reuse the browser's stored old script."""
    res = TestClient(app).get(path)
    assert res.status_code == 200
    assert res.headers["cache-control"] == "no-cache"


def test_unchanged_static_file_revalidates_cheaply():
    client = TestClient(app)
    etag = client.get("/static/app.js").headers["etag"]
    assert client.get("/static/app.js", headers={"If-None-Match": etag}).status_code == 304


def test_index_serves_the_board_page():
    res = TestClient(app).get("/")
    assert res.status_code == 200
    assert 'id="board"' in res.text and 'id="show-all"' in res.text
    assert 'id="only-move"' not in res.text  # the checkbox was removed (scoring §4)


def test_position_by_id_includes_fen_dests_and_labels(client, bank):
    body = client.get("/api/position", params={"id": bank["opening"]}).json()
    assert body["id"] == bank["opening"]
    assert body["fen"] == OPENING_FEN
    assert body["turn"] == "white"
    assert body["phase"] == "opening" and body["opening"] == "Test Opening"
    assert "e4" in body["dests"]["e2"]


def test_random_position_is_a_playable_one(client, bank):
    # Only the made-up positions have scores for this test's engine version.
    served = {client.get("/api/position").json()["id"] for _ in range(20)}
    assert served <= {bank["mate"], bank["opening"]}


def test_position_without_scores_is_not_served(client, bank):
    res = client.get("/api/position", params={"id": bank["dead"]})
    assert res.status_code == 404
    assert client.get("/api/position", params={"id": 10**12}).status_code == 404


def test_best_move_in_an_only_move_position(client, bank):
    body = client.post("/api/move", json={"position_id": bank["mate"], "move": "d1d8"}).json()
    assert body["verdict"]["acceptable"] and body["verdict"]["text"] == "Acceptable (1st of 1)"
    assert body["count_text"] == "1 move was acceptable here"
    assert [m["san"] for m in body["arrows"]] == ["Rd8#"]
    assert body["second_best"]["san"] == "h3"
    assert body["second_best"]["label"] == "h3: misses the mate"
    assert "only_move_claim" not in body  # the claim was removed (scoring §4)


def test_acceptable_move_without_an_arrow(client, bank):
    body = client.post("/api/move", json={"position_id": bank["opening"], "move": "c2c4"}).json()
    assert body["verdict"]["text"] == "Acceptable (4th of 4)"
    assert [m["san"] for m in body["arrows"]] == ["e4", "d4", "Nf3"]
    assert len(body["acceptable"]) == 4
    assert body["second_best"] is None


def test_move_outside_the_set_is_not_acceptable(client, bank):
    body = client.post("/api/move", json={"position_id": bank["opening"], "move": "g2g4"}).json()
    assert not body["verdict"]["acceptable"]
    assert body["verdict"]["text"].startswith("Not acceptable (lost ")


def test_legal_move_without_a_stored_score_is_409(client, bank):
    # a2a3 is legal but this made-up position has no score for it (a real one always does).
    res = client.post("/api/move", json={"position_id": bank["opening"], "move": "a2a3"})
    assert res.status_code == 409


@pytest.mark.parametrize("move", ["d1d9", "e2e4", "zz"])
def test_bad_move_is_400(client, bank, move):
    res = client.post("/api/move", json={"position_id": bank["mate"], "move": move})
    assert res.status_code == 400


def test_move_in_unknown_position_is_404(client):
    res = client.post("/api/move", json={"position_id": 10**12, "move": "e2e4"})
    assert res.status_code == 404


def test_stats_endpoint_answers(client):
    assert client.get("/api/stats").status_code == 200


def test_unreachable_database_says_503_but_other_errors_stay_500():
    def down():
        raise OperationalError("SELECT 1", {}, Exception("connection refused"))
        yield  # a generator dependency, like get_conn

    def bug():
        raise IntegrityError("INSERT", {}, Exception("constraint"))
        yield

    try:
        app.dependency_overrides[get_conn] = down
        res = TestClient(app).get("/api/position")
        assert res.status_code == 503 and "OperationalError" in res.json()["detail"]
        app.dependency_overrides[get_conn] = bug
        res = TestClient(app, raise_server_exceptions=False).get("/api/position")
        assert res.status_code == 500
    finally:
        app.dependency_overrides.clear()


def test_without_a_database_the_api_says_503(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    app_module._db.cache_clear()
    try:
        res = TestClient(app).get("/api/position")
        assert res.status_code == 503 and "DATABASE_URL" in res.json()["detail"]
    finally:
        app_module._db.cache_clear()


# ---------------------------------------------------------------- checkmate mode

# Mate in 2: 1. Re8+ Rxe8 (forced) 2. Rxe8#.
M2_FEN = "2r3k1/5ppp/8/8/8/8/4RPPP/4R1K1 w - - 0 1"


@pytest.fixture
def mate_puzzle(conn):
    pid = conn.execute(
        insert(positions)
        .values(fen=M2_FEN, fen_key="app-test-m2", side_to_move="w", phase="endgame")
        .returning(positions.c.id)
    ).scalar_one()
    return conn.execute(
        insert(position_sources)
        .values(
            position_id=pid,
            source="mate_puzzle",
            source_ref="app-test-m2",
            fullmove_number=1,
            moves_to_position=["Kg8"],
            puzzle_solution=["e2e8", "c8e8", "e1e8"],
            mate_in=2,
        )
        .returning(position_sources.c.id)
    ).scalar_one()


def test_index_has_the_mode_toggle_and_level_checkboxes():
    res = TestClient(app).get("/")
    assert 'id="mode-best"' in res.text and 'id="mode-mate"' in res.text
    assert 'id="levels"' in res.text


def test_mate_levels_lists_five_levels_and_the_defaults(client):
    body = client.get("/api/mate/levels").json()
    assert [lv["label"] for lv in body["levels"]][-1] == "Mate in 5+"
    assert body["default_levels"] == [2]
    assert body["auto_next_delay_ms"] == 700


def test_next_button_and_auto_next_sit_under_the_board(client):
    """On a small screen the side panel stacks below the board, so the button lives with it."""
    html = client.get("/").text
    board_col = html[html.index('class="board-col"') : html.index('class="side"')]
    assert 'id="next"' in board_col and 'id="auto-next"' in board_col


def test_retry_button_is_a_symbol_under_the_board_and_starts_disabled(client):
    """Retry shows ↻, not a word; it stays named for screen readers and greyed out until a move."""
    html = client.get("/").text
    board_col = html[html.index('class="board-col"') : html.index('class="side"')]
    start = board_col.index('id="retry"')
    tag = board_col[board_col.rindex("<button", 0, start) : board_col.index("</button>", start)]
    assert "&#x21BB;" in tag and 'aria-label="Retry"' in tag and "disabled" in tag
    assert ">Retry<" not in tag


def test_mate_next_serves_a_puzzle_without_its_solution(client, mate_puzzle):
    # The default levels here are [2]; the real bank may hold other mate-in-2 puzzles too.
    body = client.get("/api/mate/next").json()
    assert body["mate_in"] == 2 and body["level_label"] == "Mate in 2"
    assert "solution" not in body and "puzzle_solution" not in body
    body = client.get("/api/mate/next", params={"levels": "2"}).json()
    assert body["level"] == 2


@pytest.mark.parametrize("levels", ["", "0", "6", "x"])
def test_mate_next_with_bad_levels_is_400(client, levels):
    assert client.get("/api/mate/next", params={"levels": levels}).status_code == 400


def test_mate_move_plays_the_line_to_mate(client, mate_puzzle):
    first = client.post("/api/mate/move", json={"puzzle_id": mate_puzzle, "move": "e2e8"}).json()
    assert first["status"] == "correct" and first["reply"]["san"] == "Rxe8"
    done = client.post(
        "/api/mate/move",
        json={"puzzle_id": mate_puzzle, "moves_so_far": ["e2e8", "c8e8"], "move": "e1e8"},
    ).json()
    assert done["status"] == "solved" and done["moves_played"] == "1. Re8+ Rxe8 2. Rxe8#"


def test_mate_move_wrong_move_returns_the_solution(client, mate_puzzle):
    body = client.post("/api/mate/move", json={"puzzle_id": mate_puzzle, "move": "h2h3"}).json()
    assert body["status"] == "failed" and body["solution_text"] == "1. Re8+ Rxe8 2. Rxe8#"


@pytest.mark.parametrize(
    "payload",
    [{"move": "e2e9"}, {"move": "a1a2"}, {"move": "e1e8", "moves_so_far": ["h2h3", "h7h6"]}],
)
def test_mate_move_bad_input_is_400(client, mate_puzzle, payload):
    res = client.post("/api/mate/move", json={"puzzle_id": mate_puzzle, **payload})
    assert res.status_code == 400


def test_mate_move_unknown_puzzle_is_404(client):
    res = client.post("/api/mate/move", json={"puzzle_id": 10**12, "move": "e2e4"})
    assert res.status_code == 404


# ---------------------------------------------------------------- close app


@pytest.fixture
def shutdown_calls():
    """Fake shutdown actions: record calls instead of stopping Docker or exiting."""
    calls = []
    app.dependency_overrides[app_module.get_shutdown_actions] = lambda: app_module.ShutdownActions(
        stop_database=lambda: calls.append("stop") or True,
        exit_app=lambda: calls.append("exit"),
    )
    try:
        yield calls
    finally:
        app.dependency_overrides.pop(app_module.get_shutdown_actions, None)


def test_shutdown_without_the_header_does_nothing(shutdown_calls):
    """Another website can POST to localhost, but can't add the custom header."""
    res = TestClient(app).post("/api/shutdown")
    assert res.status_code == 403
    assert shutdown_calls == []


def test_shutdown_with_a_wrong_header_value_does_nothing(shutdown_calls):
    res = TestClient(app).post("/api/shutdown", headers={"X-Chess-Training": "yes"})
    assert res.status_code == 403 and shutdown_calls == []


def test_shutdown_stops_the_database_then_exits_after_replying(shutdown_calls):
    res = TestClient(app).post("/api/shutdown", headers={"X-Chess-Training": "close"})
    assert res.status_code == 200
    assert res.json() == {"database_stopped": True}
    assert shutdown_calls == ["stop", "exit"]


def test_shutdown_reports_a_database_that_did_not_stop(shutdown_calls):
    app.dependency_overrides[app_module.get_shutdown_actions] = lambda: app_module.ShutdownActions(
        stop_database=lambda: False, exit_app=lambda: shutdown_calls.append("exit")
    )
    res = TestClient(app).post("/api/shutdown", headers={"X-Chess-Training": "close"})
    assert res.json() == {"database_stopped": False}
    assert shutdown_calls == ["exit"]  # the app still exits


def test_shutdown_refuses_other_sites_preflight():
    """A cross-site request with the custom header needs a CORS preflight; the app grants none."""
    res = TestClient(app).options(
        "/api/shutdown",
        headers={
            "Origin": "https://example.com",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "x-chess-training",
        },
    )
    assert "access-control-allow-origin" not in res.headers


@pytest.mark.parametrize("path", ["/", "/reports"])
def test_both_pages_have_the_close_app_button(path):
    html = TestClient(app).get(path).text
    nav = html[html.index('<nav class="tabs"') : html.index("</nav>")]
    assert 'id="close-app"' in nav
    assert '<script type="module" src="/static/close_app.js"></script>' in html


def test_show_mate_number_box_starts_checked_and_levels_stay(client):
    """Hiding N while solving is opt-in; the level checkboxes are still there."""
    html = client.get("/").text
    start = html.index('id="show-mate-n"')
    tag = html[html.rindex("<input", 0, start) : html.index(">", start)]
    assert "checked" in tag
    assert 'id="levels"' in html


def test_colour_code_controls_sit_under_the_board(client):
    """Colour code (specs/colour_code_spec.md): the switch, three styles and three sides."""
    html = client.get("/").text
    board_col = html[html.index('class="board-col"') : html.index('class="side"')]
    assert 'id="cc-on"' in board_col
    for value in ("dots", "strongest", "weakest", "split", "threats", "mine", "theirs", "both"):
        assert f'<option value="{value}">' in board_col
    assert client.get("/static/colour_code.js").status_code == 200
