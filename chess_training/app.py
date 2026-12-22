"""FastAPI app: serves the board page and the game API.

The game plays positions from the bank and judges moves from their stored scores, so no
engine runs while the player plays (specs/position_pipeline_spec.md §6, step 6). Checkmate mode
(specs/mate_mode_spec.md) plays mate-in-N puzzles from their stored solutions, under /api/mate.
The Reports tab (/reports, specs/reports_spec.md) only reads, under /api/reports.

Run: uv run --env-file .env uvicorn chess_training.app:app --reload   then open http://localhost:8000
"""

from __future__ import annotations

import os
import random
import subprocess
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Annotated

import chess
from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sqlalchemy import Connection
from sqlalchemy.exc import DBAPIError, InterfaceError, OperationalError

from chess_training.acceptance import AcceptanceSettings, acceptable_set, load_moves
from chess_training.config import ROOT, load_config
from chess_training.game import (
    GameSettings,
    is_playable,
    load_position,
    move_result,
    pick_position_id,
    playable_ids,
    position_payload,
)
from chess_training.games import GamesSettings
from chess_training.live_engine import (
    BadRequest,
    EngineMissing,
    LiveEngine,
    LiveSettings,
    analyse_position,
)
from chess_training.mate import LEVELS, judge, level_label, load_puzzle, parse_levels
from chess_training.mate import pick_puzzle as pick_mate_puzzle
from chess_training.mate import puzzle_payload as mate_puzzle_payload
from chess_training.reports import SOURCES as REPORT_SOURCES
from chess_training.reports import report as piece_by_move_report
from chess_training.scoring import stats as scoring_stats

STATIC = Path(__file__).resolve().parents[1] / "static"

app = FastAPI(title="chess_training")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.middleware("http")
async def _no_stale_page_files(request: Request, call_next):
    """Pages and their scripts and styles carry `Cache-Control: no-cache`, so the browser checks
    for a new version on every load (a cheap 304 when nothing changed). Without it, a plain
    refresh after an update could pair the new page with the browser's stored old script."""
    response = await call_next(request)
    if not request.url.path.startswith("/api/"):
        response.headers.setdefault("Cache-Control", "no-cache")
    return response


# ---------------------------------------------------------------- close app (the user's request,
# 2026-12-22): stop the database container, then exit. The launcher (scripts/run_app.ps1) waits
# on this process, so its window closes when the app exits.
SHUTDOWN_HEADER = "X-Chess-Training"
SHUTDOWN_VALUE = "close"


@dataclass(frozen=True)
class ShutdownActions:
    stop_database: Callable[[], bool]  # True if the container stopped
    exit_app: Callable[[], None]


def _stop_database() -> bool:
    """`docker compose stop`: the container stops and its volume (the data) stays."""
    try:
        done = subprocess.run(  # noqa: S603 - fixed command, no user input
            ["docker", "compose", "stop"],  # noqa: S607
            cwd=ROOT,
            capture_output=True,
            timeout=60,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return done.returncode == 0


def _exit_app() -> None:
    time.sleep(0.3)  # let the reply reach the page first
    os._exit(0)


def get_shutdown_actions() -> ShutdownActions:
    """Tests override this, so they never stop Docker or exit."""
    return ShutdownActions(_stop_database, _exit_app)


# ---------------------------------------------------------------- engine analysis
# (specs/analysis_spec.md): Stockfish runs live only here, when the player presses Analyze
# after their move. Verdicts never use it.


@cache
def _live_engine() -> LiveEngine:
    return LiveEngine(LiveSettings.from_config())


def get_live_engine() -> LiveEngine:
    """Tests override this with a fake engine."""
    return _live_engine()


class AnalyseRequest(BaseModel):
    fen: str
    move: str | None = None  # UCI, played before the analysis (your move, or an explored one)
    pov: str  # "white" | "black": the side the player moved for


@app.post("/api/analyse")
def analyse(req: AnalyseRequest, engine: Annotated[LiveEngine, Depends(get_live_engine)]) -> dict:
    try:
        return analyse_position(engine, req.fen, req.move, req.pov, engine.settings.max_plies)
    except BadRequest as exc:
        raise HTTPException(400, str(exc)) from exc
    except EngineMissing as exc:
        raise HTTPException(503, str(exc)) from exc


@app.post("/api/shutdown")
def shutdown(
    background: BackgroundTasks,
    actions: Annotated[ShutdownActions, Depends(get_shutdown_actions)],
    x_chess_training: Annotated[str | None, Header()] = None,
) -> dict:
    """Close the app from its own page. The custom header is the guard: another website can't
    send it to localhost without a CORS preflight, which this app never allows."""
    if x_chess_training != SHUTDOWN_VALUE:
        raise HTTPException(403, f"Missing the {SHUTDOWN_HEADER} header")
    stopped = actions.stop_database()
    background.add_task(actions.exit_app)  # runs after the reply is sent
    return {"database_stopped": stopped}


@app.exception_handler(OperationalError)
@app.exception_handler(InterfaceError)
def _database_error(request: Request, exc: DBAPIError) -> JSONResponse:
    """The database is down or unreachable. Other database errors (a constraint violation, a
    bad query) are bugs and stay 500s, so they don't look like an outage."""
    return JSONResponse(
        status_code=503, content={"detail": f"Database unavailable: {type(exc).__name__}"}
    )


@cache
def _db():
    """One SQLAlchemy engine (and connection pool) for the app, created on first use."""
    from chess_training.db import get_engine

    return get_engine()


def get_conn() -> Iterator[Connection]:
    """A database connection for one request. Tests override this with a rolled-back one."""
    try:
        engine = _db()
    except RuntimeError as exc:  # DATABASE_URL not set
        raise HTTPException(503, str(exc)) from exc
    with engine.connect() as conn:
        yield conn


@dataclass(frozen=True)
class GameConfig:
    acceptance: AcceptanceSettings
    game: GameSettings
    engine_version: str


@cache
def _game_config() -> GameConfig:
    return GameConfig(
        acceptance=AcceptanceSettings.from_config(),
        game=GameSettings.from_config(),
        engine_version=load_config()["engine"]["version"],
    )


def get_game_config() -> GameConfig:
    """The settings the game runs with. Tests override this to use their own engine version."""
    return _game_config()


DbConn = Annotated[Connection, Depends(get_conn)]
Config = Annotated[GameConfig, Depends(get_game_config)]

_rng = random.Random()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/reports")
def reports_page() -> FileResponse:
    return FileResponse(STATIC / "reports.html")


@app.get("/api/position")
def get_position(conn: DbConn, cfg: Config, id: int | None = None) -> dict:
    picked = id is None
    if picked:
        # Lists every playable id (~90 ms on the full bank). Fine locally; cache it if the
        # bank or the traffic grows.
        try:
            id = pick_position_id(playable_ids(conn, cfg.engine_version), cfg.game, _rng)
        except LookupError as exc:
            raise HTTPException(503, str(exc)) from exc
    row = load_position(conn, id)
    if row is None:
        raise HTTPException(404, f"Unknown position id: {id}")
    if not picked and not is_playable(conn, id, cfg.engine_version):
        raise HTTPException(404, f"Position {id} has no stored scores (or no legal moves)")
    return position_payload(row)


class MoveRequest(BaseModel):
    position_id: int
    move: str  # UCI, e.g. "e2e4"; a missing promotion piece defaults to queen


def parse_move(board: chess.Board, uci: str) -> chess.Move:
    try:
        move = chess.Move.from_uci(uci)
    except ValueError as exc:
        raise HTTPException(400, f"Not a UCI move: {uci}") from exc
    # PLACEHOLDER (STATUS.md P4, promotion picker): a promotion without a piece is a queen.
    if (
        move.promotion is None
        and board.piece_type_at(move.from_square) == chess.PAWN
        and chess.square_rank(move.to_square) in (0, 7)
    ):
        move = chess.Move(move.from_square, move.to_square, promotion=chess.QUEEN)
    if move not in board.legal_moves:
        raise HTTPException(400, f"Illegal move in this position: {uci}")
    return move


@app.post("/api/move")
def post_move(
    req: MoveRequest,
    conn: DbConn,
    cfg: Config,
) -> dict:
    row = load_position(conn, req.position_id)
    if row is None:
        raise HTTPException(404, f"Unknown position id: {req.position_id}")
    move = parse_move(chess.Board(row.fen), req.move)
    moves = load_moves(conn, req.position_id, cfg.engine_version)
    if not moves:
        raise HTTPException(404, f"Position {req.position_id} has no stored scores")
    acc = acceptable_set(moves, cfg.acceptance)
    try:
        result = move_result(acc, move.uci(), cfg.game)
    except ValueError as exc:  # a legal move without a stored score: the analysis is incomplete
        raise HTTPException(409, str(exc)) from exc
    return result


@app.get("/api/stats")
def get_stats(conn: DbConn) -> dict:
    """The player's accuracy figures (specs/scoring_spec.md). Needs the database."""
    return scoring_stats(conn)


# ---------------------------------------------------------------- checkmate mode


@cache
def _mate_config() -> dict:
    # PLACEHOLDER (mate_mode_spec open question "Default level selection"): all five levels.
    section = load_config().get("mate_mode") or {}
    return {
        "default_levels": parse_levels(section.get("default_levels", LEVELS)),
        # Auto-next (the user's request, 2026-12-18): pause after a solve before the next puzzle.
        "auto_next_delay_ms": int(section.get("auto_next_delay_ms", 1500)),
    }


def get_mate_config() -> dict:
    """Checkmate mode's settings. Tests override this."""
    return _mate_config()


MateConfig = Annotated[dict, Depends(get_mate_config)]


def _levels_param(levels: str | None, cfg: dict) -> list[int]:
    if levels is None:
        return cfg["default_levels"]
    try:
        return parse_levels(int(v) for v in levels.split(",") if v.strip())
    except ValueError as exc:
        raise HTTPException(400, f"Bad levels {levels!r}: {exc}") from exc


@app.get("/api/mate/levels")
def get_mate_levels(cfg: MateConfig) -> dict:
    """The levels the page offers as checkboxes, and which are checked at first."""
    return {
        "levels": [{"level": lv, "label": level_label(lv)} for lv in LEVELS],
        "default_levels": cfg["default_levels"],
        "auto_next_delay_ms": cfg.get("auto_next_delay_ms", 1500),
    }


@app.get("/api/mate/next")
def get_mate_next(conn: DbConn, cfg: MateConfig, levels: str | None = None) -> dict:
    """A random puzzle from the selected levels (comma-separated, e.g. "1,2,5"; 5 means 5+)."""
    selected = _levels_param(levels, cfg)
    try:
        puzzle_id = pick_mate_puzzle(conn, selected, _rng)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    return mate_puzzle_payload(load_puzzle(conn, puzzle_id))


class MateMoveRequest(BaseModel):
    puzzle_id: int
    moves_so_far: list[str] = []  # UCI, the solution's moves played so far (player + defender)
    move: str  # UCI; a promotion without a piece is decided by mate.promotion_for


@app.post("/api/mate/move")
def post_mate_move(req: MateMoveRequest, conn: DbConn) -> dict:
    puzzle = load_puzzle(conn, req.puzzle_id)
    if puzzle is None:
        raise HTTPException(404, f"Unknown checkmate puzzle id: {req.puzzle_id}")
    try:
        return judge(puzzle, req.moves_so_far, req.move)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


# ---------------------------------------------------------------- reports


def get_games_settings() -> GamesSettings:
    """Where the games sample lives. Tests override this."""
    return GamesSettings.from_config()


@cache
def _games_report(path: str, mtime: float, settings: GamesSettings) -> dict:
    # Keyed on the file's path and modification time: re-fetching the sample refreshes it.
    return piece_by_move_report("games", settings=settings).as_dict()


@app.get("/api/reports/piece-by-move")
def get_piece_by_move(
    settings: Annotated[GamesSettings, Depends(get_games_settings)],
    conn: DbConn,
    source: str = "games",
) -> dict:
    """Which piece type moves at each move number (counts per side; the page makes shares)."""
    if source not in REPORT_SOURCES:
        raise HTTPException(400, f"Unknown source {source!r}: use one of {list(REPORT_SOURCES)}")
    if source == "book":
        return piece_by_move_report("book", conn=conn, settings=settings).as_dict()
    path = settings.path()
    if not path.exists():
        raise HTTPException(
            404, "No games sample yet. Fetch it with: uv run python scripts/get_games.py"
        )
    return _games_report(str(path), path.stat().st_mtime, settings)
