"""A sample of real games from the Lichess games database (specs/reports_spec.md §3).

The monthly file is about 31 GB, so `scripts/get_games.py` streams it and stops after the first
`n_games` games, keeping only what the reports need: each game's first `plies` moves in SAN, its
speed, both ratings and the result. They are saved as Parquet under data/raw/games/.

PLACEHOLDERS (open questions in the spec, config.yaml `games:`):
- which games: the first `n_games` rated games of `month`, all speeds (they all come from the
  month's first hours);
- pinning: the whole file can't be checksummed without downloading it, so `sha256` covers the
  text of the games taken. A changed file fails the check.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from chess_training.config import ROOT, load_config

SHA_KEY = b"games_text_sha256"  # Parquet metadata: the checksum of the games' text

# Movetext noise: {comments} (clocks, evals), $NAGs, move numbers like "12." or "12...".
_COMMENT = re.compile(r"\{[^}]*\}")
_NAG = re.compile(r"\$\d+")
_MOVE_NUMBER = re.compile(r"^\d+\.(\.\.)?$")
_RESULTS = {"1-0", "0-1", "1/2-1/2", "*"}
_HEADER = re.compile(r'^\[(\w+) "(.*)"\]\s*$')


@dataclass(frozen=True)
class GamesSettings:
    url: str
    month: str
    n_games: int
    plies: int
    sha256: str | None  # None until pinned

    @classmethod
    def from_config(cls, section: dict | None = None) -> GamesSettings:
        s = section if section is not None else load_config()["games"]
        return cls(
            url=str(s["url"]).format(month=s["month"]),
            month=str(s["month"]),
            n_games=int(s["n_games"]),
            plies=int(s["plies"]),
            sha256=str(s["sha256"]) if s.get("sha256") else None,
        )

    def path(self) -> Path:
        cfg = load_config()
        name = f"lichess_{self.month}_first{self.n_games}.parquet"
        return ROOT / cfg["data"]["raw_dir"] / "games" / name


@dataclass(frozen=True)
class Game:
    headers: dict[str, str]
    movetext: str


def read_games(lines: Iterable[str]) -> Iterator[tuple[Game, str]]:
    """PGN games from text lines, each with its exact text (for the checksum)."""
    headers: dict[str, str] = {}
    moves: list[str] = []
    text: list[str] = []
    for line in lines:
        m = _HEADER.match(line)
        if m and moves:  # a new game starts: the previous one is complete
            yield Game(headers, " ".join(moves)), "".join(text)
            headers, moves, text = {}, [], []
        text.append(line)
        if m:
            headers[m.group(1)] = m.group(2)
        elif line.strip():
            moves.append(line.strip())
    if moves:
        yield Game(headers, " ".join(moves)), "".join(text)


def first_sans(movetext: str, plies: int) -> list[str]:
    """The first `plies` moves in SAN, without comments, NAGs, numbers, annotations or result."""
    tokens = _NAG.sub(" ", _COMMENT.sub(" ", movetext)).split()
    sans = []
    for t in tokens:
        if _MOVE_NUMBER.match(t) or t in _RESULTS:
            continue
        sans.append(t.rstrip("!?"))
        if len(sans) == plies:
            break
    return sans


def speed(event: str) -> str:
    """ "Rated Blitz game" -> "blitz"; "Rated Bullet tournament https://…" -> "bullet"."""
    words = event.split()
    if words and words[0] == "Rated":
        words = words[1:]
    return words[0].lower() if words else "unknown"


def _elo(value: str | None) -> int | None:
    return int(value) if value and value.isdigit() else None


def sample(lines: Iterable[str], settings: GamesSettings) -> tuple[pd.DataFrame, str]:
    """The first `n_games` games as a table, and the SHA-256 of their text."""
    digest = hashlib.sha256()
    rows = []
    for game, text in read_games(lines):
        digest.update(text.encode("utf-8"))
        h = game.headers
        rows.append(
            {
                "game_id": h.get("Site", "").rsplit("/", 1)[-1],
                "speed": speed(h.get("Event", "")),
                "white_elo": _elo(h.get("WhiteElo")),
                "black_elo": _elo(h.get("BlackElo")),
                "result": h.get("Result"),
                "moves": first_sans(game.movetext, settings.plies),
            }
        )
        if len(rows) == settings.n_games:
            break
    df = pd.DataFrame(rows).astype({"white_elo": "Int64", "black_elo": "Int64"})
    return df, digest.hexdigest()


def save(df: pd.DataFrame, path: Path, text_sha256: str) -> None:
    """Write the table as Parquet, with the text checksum in its metadata."""
    table = pa.Table.from_pandas(df, preserve_index=False)
    meta = {**(table.schema.metadata or {}), SHA_KEY: text_sha256.encode()}
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    pq.write_table(table.replace_schema_metadata(meta), tmp)
    tmp.replace(path)


def saved_sha256(path: Path) -> str | None:
    """The text checksum stored in a saved sample, or None if there is no file."""
    if not path.exists():
        return None
    meta = pq.read_schema(path).metadata or {}
    value = meta.get(SHA_KEY)
    return value.decode() if value else None


def load(settings: GamesSettings | None = None) -> pd.DataFrame:
    """The saved sample. Raises FileNotFoundError with the command to fetch it."""
    settings = settings or GamesSettings.from_config()
    path = settings.path()
    if not path.exists():
        raise FileNotFoundError(
            f"No games sample at {path}. Fetch it with: uv run python scripts/get_games.py"
        )
    return pd.read_parquet(path)
