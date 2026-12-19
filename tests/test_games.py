"""The Lichess games sample (chess_training/games.py, reports_spec §3), on synthetic PGN."""

from __future__ import annotations

import io

import pytest

from chess_training.games import (
    GamesSettings,
    first_sans,
    read_games,
    sample,
    save,
    saved_sha256,
    speed,
)

PGN = """[Event "Rated Blitz game"]
[Site "https://lichess.org/abcd1234"]
[WhiteElo "1500"]
[BlackElo "1610"]
[Result "0-1"]

1. e4 { [%clk 0:03:00] } 1... c5 { [%clk 0:03:00] } 2. Nf3?! $6 2... d6 3. O-O-O!! 0-1

[Event "Rated Bullet tournament https://lichess.org/tournament/xyz"]
[Site "https://lichess.org/efgh5678"]
[WhiteElo "?"]
[BlackElo "2001"]
[Result "1-0"]

1. d4 { [%eval 0.2] [%clk 0:01:00] } 1... Nf6 2. c4 1-0

[Event "Rated Rapid game"]
[Site "https://lichess.org/ijkl9012"]
[Result "1/2-1/2"]

1. e4 e5 1/2-1/2
"""


def settings(n_games=2, plies=3) -> GamesSettings:
    return GamesSettings(
        url="https://example.test/{month}",
        month="2026-11",
        n_games=n_games,
        plies=plies,
        sha256=None,
    )


def test_read_games_splits_games_and_keeps_their_text():
    games = list(read_games(io.StringIO(PGN)))
    assert len(games) == 3
    first, text = games[0]
    assert first.headers["Site"].endswith("abcd1234")
    assert text.startswith('[Event "Rated Blitz game"]') and "3. O-O-O!!" in text
    assert "efgh5678" not in text


def test_first_sans_drops_comments_numbers_nags_annotations_and_result():
    game, _ = next(read_games(io.StringIO(PGN)))
    assert first_sans(game.movetext, 10) == ["e4", "c5", "Nf3", "d6", "O-O-O"]
    assert first_sans(game.movetext, 2) == ["e4", "c5"]


@pytest.mark.parametrize(
    ("event", "expected"),
    [
        ("Rated Blitz game", "blitz"),
        ("Rated Bullet tournament https://lichess.org/tournament/xyz", "bullet"),
        ("Rated UltraBullet game", "ultrabullet"),
        ("", "unknown"),
    ],
)
def test_speed(event, expected):
    assert speed(event) == expected


def test_sample_stops_after_n_games_and_is_reproducible():
    df, digest = sample(io.StringIO(PGN), settings(n_games=2))
    assert df["game_id"].tolist() == ["abcd1234", "efgh5678"]
    assert df["speed"].tolist() == ["blitz", "bullet"]
    assert df["moves"].tolist() == [["e4", "c5", "Nf3"], ["d4", "Nf6", "c4"]]
    assert df["white_elo"].isna().tolist() == [False, True]  # "?" isn't a rating
    assert sample(io.StringIO(PGN), settings(n_games=2))[1] == digest
    assert sample(io.StringIO(PGN), settings(n_games=3))[1] != digest


def test_save_keeps_the_checksum(tmp_path):
    df, digest = sample(io.StringIO(PGN), settings())
    path = tmp_path / "games" / "sample.parquet"
    assert saved_sha256(path) is None
    save(df, path, digest)
    assert saved_sha256(path) == digest


def test_settings_from_config():
    s = GamesSettings.from_config()
    assert s.url.endswith(f"lichess_db_standard_rated_{s.month}.pgn.zst")
    assert (s.n_games, s.plies) == (100_000, 20)
    assert s.sha256 and len(s.sha256) == 64
