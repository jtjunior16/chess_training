"""Which bank positions belong to the find-a-good-move game (specs/mate_mode_spec.md §5).

The one place that decides it. A position is left out of the main game when it has a
`mate_puzzle` source (imported for checkmate mode) and no main-game source (an opening line or a
bank puzzle). Every other position belongs to the main game as before, so a mate puzzle whose
board is already in the bank stays playable there.

Two code paths use it, so the guarantee doesn't rest on either one alone:
- the batch analysis only scores main-game positions (`analysis.pending`), and
- the game only serves main-game positions (`game.playable_ids`, `game.is_playable`), even if
  something else gave a checkmate-only position scores.

PLACEHOLDER (open question in the spec, "serving the new mate puzzles in the main game later"):
config.yaml `mate_mode.new_puzzles_in_main_game: false`. Set it to true and every position counts,
so the next analysis run scores the mate puzzles and the game then serves them.
"""

from __future__ import annotations

from sqlalchemy import ColumnElement, and_, exists, or_, true

from chess_training.config import load_config
from chess_training.db import position_sources, positions

MAIN_GAME_SOURCES = ("opening", "puzzle")
CHECKMATE_ONLY_SOURCES = ("mate_puzzle",)


def new_puzzles_in_main_game(cfg: dict | None = None) -> bool:
    cfg = cfg if cfg is not None else load_config()
    return bool(cfg.get("mate_mode", {}).get("new_puzzles_in_main_game", False))


def in_main_game(include_mate_puzzles: bool | None = None) -> ColumnElement[bool]:
    """A WHERE condition on `positions`: true for positions the main game may analyse and serve.

    `include_mate_puzzles` defaults to the config value; tests pass it explicitly.
    """
    if include_mate_puzzles is None:
        include_mate_puzzles = new_puzzles_in_main_game()
    if include_mate_puzzles:
        return true()
    return or_(_has_source(MAIN_GAME_SOURCES), ~_has_source(CHECKMATE_ONLY_SOURCES))


def _has_source(sources: tuple[str, ...]) -> ColumnElement[bool]:
    return exists().where(
        and_(
            position_sources.c.position_id == positions.c.id,
            position_sources.c.source.in_(sources),
        )
    )
