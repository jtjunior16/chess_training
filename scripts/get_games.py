"""Stream the first games of the pinned Lichess games file into data/raw/games/ (Parquet).

Usage: uv run python scripts/get_games.py

Settings are in config.yaml under `games:` (specs/reports_spec.md). Only the start of the ~31 GB
file is downloaded: the stream stops after `n_games` games (100,000 is about 33 MB, a few
seconds). The checksum covers the text of the games taken; if Lichess ever changes the file,
the check fails rather than the sample changing silently. With `sha256` empty, the script
prints the checksum to pin and saves nothing.
"""

from __future__ import annotations

import io
import sys
import time
from pathlib import Path

import zstandard

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from chess_training.download import open_url  # noqa: E402
from chess_training.games import GamesSettings, sample, save, saved_sha256  # noqa: E402


def main() -> None:
    settings = GamesSettings.from_config()
    path = settings.path()
    if settings.sha256 and saved_sha256(path) == settings.sha256:
        print(f"{path.name}: already present (checksum matches config)")
        return
    print(f"Streaming the first {settings.n_games:,} games of {settings.url}")
    start = time.time()
    with open_url(settings.url) as resp:
        reader = zstandard.ZstdDecompressor().stream_reader(resp)
        lines = io.TextIOWrapper(reader, encoding="utf-8", newline="")
        df, digest = sample(lines, settings)
    took = time.time() - start
    if len(df) < settings.n_games:
        raise SystemExit(f"The file ended after {len(df):,} games, fewer than {settings.n_games:,}")
    if settings.sha256 is None:
        raise SystemExit(
            f"Read {len(df):,} games in {took:.0f} s. Nothing saved: pin them first by setting "
            f"games.sha256 in config.yaml to\n  {digest}"
        )
    if digest != settings.sha256:
        raise SystemExit(
            f"Checksum mismatch: expected {settings.sha256}, got {digest}. The games file has "
            "changed. To use it, set games.sha256 in config.yaml (this changes the sample)."
        )
    save(df, path, digest)
    print(f"Saved {len(df):,} games to {path} in {took:.0f} s (checksum verified)")


if __name__ == "__main__":
    main()
