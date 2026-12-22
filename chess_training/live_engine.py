"""Live engine analysis after a move, on request (specs/analysis_spec.md).

The game's verdicts come only from stored scores. This module runs the pinned Stockfish live,
and only when the player presses Analyze after their move (§1). One engine process serves the
app: it starts on the first request and handles one analysis at a time (§8).

`analyse_position` does the chess side (checking the FEN, applying an explored move, building
the reply). It takes any object with an `analyse(board)` method, so tests can pass a fake.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass

import chess
import chess.engine

from chess_training.config import engine_path, load_config
from chess_training.game import legal_dests


@dataclass(frozen=True)
class LiveSettings:
    depth: int  # decided (§8): 18, the stored scores' depth
    lines: int  # PLACEHOLDER (open question "how many lines"): 3
    max_plies: int  # PLACEHOLDER (open question "how many moves of each line"): 10
    max_seconds: float  # PLACEHOLDER (open question "a time cap"): 3
    threads: int
    hash_mb: int

    @classmethod
    def from_config(cls) -> LiveSettings:
        s = load_config()["live_analysis"]
        return cls(
            depth=int(s["depth"]),
            lines=int(s["lines"]),
            max_plies=int(s["max_plies"]),
            max_seconds=float(s["max_seconds"]),
            threads=int(s["threads"]),
            hash_mb=int(s["hash_mb"]),
        )


class EngineMissing(RuntimeError):
    """The Stockfish binary isn't there (§8: the panel names the download script)."""


class LiveEngine:
    """One Stockfish process for the app. A lock makes analyses run one at a time."""

    def __init__(self, settings: LiveSettings) -> None:
        self.settings = settings
        self._lock = threading.Lock()
        self._engine: chess.engine.SimpleEngine | None = None

    def _open(self) -> chess.engine.SimpleEngine:
        path = engine_path()
        if not path.exists():
            raise EngineMissing(
                f"Stockfish not found at {path}. Run: uv run python scripts/get_stockfish.py"
            )
        eng = chess.engine.SimpleEngine.popen_uci(str(path))
        eng.configure({"Threads": self.settings.threads, "Hash": self.settings.hash_mb})
        return eng

    def analyse(self, board: chess.Board) -> list[chess.engine.InfoDict]:
        limit = chess.engine.Limit(depth=self.settings.depth, time=self.settings.max_seconds)
        with self._lock:
            for attempt in (1, 2):  # one restart if Stockfish died since the last request
                if self._engine is None:
                    self._engine = self._open()
                try:
                    return self._engine.analyse(board, limit, multipv=self.settings.lines)
                except chess.engine.EngineTerminatedError:
                    self._engine = None
                    if attempt == 2:
                        raise
        raise AssertionError("unreachable")

    def close(self) -> None:
        with self._lock:
            if self._engine is not None:
                self._engine.quit()
                self._engine = None


class BadRequest(ValueError):
    """The FEN or the move can't be analysed."""


def parse_board(fen: str) -> chess.Board:
    try:
        board = chess.Board(fen)
    except ValueError as exc:
        raise BadRequest(f"Not a valid FEN: {exc}") from exc
    if not board.is_valid():
        raise BadRequest("Not a legal position")
    return board


def apply_move(board: chess.Board, uci: str) -> chess.Move:
    """Play an explored move. A pawn reaching the last rank becomes a queen (open question
    "promotion while exploring", placeholder: always a queen, like the game)."""
    try:
        move = chess.Move.from_uci(uci)
    except ValueError as exc:
        raise BadRequest(f"Not a move: {uci}") from exc
    piece = board.piece_at(move.from_square)
    last_rank = chess.square_rank(move.to_square) in (0, 7)
    if piece and piece.piece_type == chess.PAWN and last_rank and move.promotion is None:
        move = chess.Move(move.from_square, move.to_square, promotion=chess.QUEEN)
    if move not in board.legal_moves:
        raise BadRequest(f"Illegal move: {uci}")
    return move


def score_for(info: chess.engine.InfoDict, pov: chess.Color) -> tuple[int | None, int | None]:
    """Score from the player's side (open question "which way scores read", placeholder: the
    player's view, so + is good for the side the player moved for)."""
    s = info["score"].pov(pov)
    return s.score(), s.mate()


def line_payload(board: chess.Board, info: chess.engine.InfoDict, pov: chess.Color, plies: int):
    cp, mate = score_for(info, pov)
    b = board.copy(stack=False)
    moves = []
    for move in info.get("pv", [])[:plies]:
        san = b.san(move)
        b.push(move)
        moves.append({"uci": move.uci(), "san": san, "fen": b.fen()})
    return {"score_cp": cp, "score_mate": mate, "moves": moves}


def game_over_text(board: chess.Board) -> str | None:
    if board.is_checkmate():
        return "Checkmate"
    if board.is_stalemate():
        return "Stalemate"
    if board.is_insufficient_material():
        return "Draw: not enough material to mate"
    return None


def analyse_position(engine, fen: str, move: str | None, pov: str, max_plies: int) -> dict:
    """The /api/analyse reply. `move` (UCI), if given, is played first: the player's own move
    ("After your move", §3) or an explored one (§6). `pov` is "white" or "black"."""
    if pov not in ("white", "black"):
        raise BadRequest("pov must be white or black")
    color = chess.WHITE if pov == "white" else chess.BLACK
    board = parse_board(fen)
    played = None
    if move:
        m = apply_move(board, move)
        played = {"uci": m.uci(), "san": board.san(m)}
        board.push(m)
    over = game_over_text(board)
    infos = [] if over else engine.analyse(board)
    return {
        "fen": board.fen(),
        "turn": "white" if board.turn == chess.WHITE else "black",
        "dests": legal_dests(board),
        "played": played,
        "game_over": over,
        "depth": max((int(i.get("depth", 0)) for i in infos), default=None),
        "lines": [line_payload(board, i, color, max_plies) for i in infos],
    }
