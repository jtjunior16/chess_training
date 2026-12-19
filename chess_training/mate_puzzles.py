"""Mate puzzles for checkmate mode (specs/mate_mode_spec.md §4, §5).

Reads the mate puzzles (Lichess tags mateIn1 to mateIn5) from the pinned puzzle dump, checks each
solution line, and stores it in position_sources.puzzle_solution with its mate_in (migration 0005).

How a line is read (§4): the first move in the dump's `Moves` is the opponent's move. The puzzle
starts after it, and the remaining 2N - 1 moves alternate player, defender, player…, the last one
giving checkmate. The level is the tag (mateIn5 means 5 or more); the exact N is the line's length.

Commands:
    uv run --env-file .env python -m chess_training.mate_puzzles backfill
        Fill the solution lines of the mate puzzles already in the bank, matched by Lichess puzzle
        id (source_ref). Running it twice changes nothing.
    uv run --env-file .env python -m chess_training.mate_puzzles import
        Import new mate puzzles for checkmate mode only (§5, §6): the bank's quality filter, then a
        seeded random draw per level (config.yaml `mate_mode.import_per_level`), skipping puzzles
        already in the bank. They are stored with source `mate_puzzle`; a position already in the
        bank is linked, not added twice. They get no analysis and the main game never serves them
        (pools.py). Running it twice changes nothing.
"""

from __future__ import annotations

import argparse
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field

import chess
import pandas as pd
from sqlalchemy import Connection, select, update
from sqlalchemy.dialects.postgresql import insert

from chess_training.config import load_config
from chess_training.db import get_engine, position_sources, positions
from chess_training.fen import fen_key
from chess_training.phase import PhaseSettings, label_phase
from chess_training.puzzles import CHUNK, puzzles_path, read_chunks, split_tags

# Lichess tag -> level. mateIn5 means "mate in 5 or more", so level 5 is 5+ (spec §2).
MATE_TAGS = {f"mateIn{n}": n for n in range(1, 6)}
LEVELS = (1, 2, 3, 4, 5)
TOP_LEVEL = LEVELS[-1]


class InvalidSolution(ValueError):
    """A dump row whose moves don't make a valid mate puzzle."""


@dataclass(frozen=True)
class MateLine:
    board: chess.Board  # the puzzle position, after the opponent's first move
    opponent_san: str  # that first move, shown as the last move played
    solution: list[str]  # UCI moves after it: player, defender, player…
    mate_in: int

    @property
    def fen_key(self) -> str:
        return fen_key(self.board)


def level_of(mate_in: int) -> int:
    """The level a mate in N belongs to: N itself, or the top level (5+) for longer mates."""
    return min(mate_in, TOP_LEVEL)


def mate_tag(themes: Iterable[str] | str | None) -> int | None:
    """The level from a puzzle's Lichess themes, or None if it has no mateIn tag."""
    if themes is None or (not isinstance(themes, str) and not list(themes)):
        return None
    tags = themes.split() if isinstance(themes, str) else themes
    levels = {MATE_TAGS[t] for t in tags if t in MATE_TAGS}
    if len(levels) > 1:
        raise InvalidSolution(f"several mateIn tags: {sorted(levels)}")
    return levels.pop() if levels else None


def parse_line(fen: str, moves: str, tag: int) -> MateLine:
    """Check a dump row's moves and return its mate line.

    Every move must be legal, the line must end in checkmate after the player's move, and its
    length must match the tag (exactly N for mateIn1-4, at least 5 for mateIn5).
    """
    ucis = moves.split()
    if len(ucis) < 2 or len(ucis) % 2:
        raise InvalidSolution(f"{len(ucis)} moves: expected the opponent's move plus 2N - 1")
    board = chess.Board(fen)
    start = None
    opponent_san = ""
    for i, uci in enumerate(ucis):
        move = chess.Move.from_uci(uci)
        if move not in board.legal_moves:
            raise InvalidSolution(f"move {i + 1} ({uci}) is illegal")
        if i == 0:
            opponent_san = board.san(move)
        board.push(move)
        if i == 0:
            start = board.copy()
        elif board.is_checkmate() and i < len(ucis) - 1:
            raise InvalidSolution(f"checkmate at move {i + 1}, before the line ends")
    if not board.is_checkmate():
        raise InvalidSolution("the line doesn't end in checkmate")
    mate_in = len(ucis) // 2
    if (tag < TOP_LEVEL and mate_in != tag) or (tag == TOP_LEVEL and mate_in < TOP_LEVEL):
        raise InvalidSolution(f"tagged mateIn{tag} but the line is a mate in {mate_in}")
    return MateLine(start, opponent_san, ucis[1:], mate_in)


def mate_rows(chunks: Iterable[pd.DataFrame], ids: set[str] | None = None) -> pd.DataFrame:
    """The dump rows with a mateIn tag (only those in `ids`, if given), sorted by PuzzleId."""
    kept = []
    for c in chunks:
        themes = c["Themes"].fillna("")
        mask = themes.str.contains(r"\bmateIn[1-5]\b", regex=True)
        if ids is not None:
            mask &= c["PuzzleId"].isin(ids)
        kept.append(c[mask])
    df = pd.concat(kept, ignore_index=True) if kept else pd.DataFrame()
    return df.sort_values("PuzzleId", kind="stable").reset_index(drop=True) if len(df) else df


# ---------------------------------------------------------------- backfill


def bank_mate_puzzles(conn: Connection) -> list[tuple]:
    """(source row id, puzzle id, themes, fen_key, stored solution, stored mate_in) for each
    puzzle source in the bank with a mateIn tag."""
    rows = conn.execute(
        select(
            position_sources.c.id,
            position_sources.c.source_ref,
            position_sources.c.puzzle_themes,
            positions.c.fen_key,
            position_sources.c.puzzle_solution,
            position_sources.c.mate_in,
        )
        .join(positions, positions.c.id == position_sources.c.position_id)
        .where(position_sources.c.source == "puzzle")
        .order_by(position_sources.c.source_ref)
    ).all()
    return [r for r in rows if mate_tag(r.puzzle_themes) is not None]


@dataclass
class BackfillResult:
    counts: Counter = field(default_factory=Counter)
    problems: list[str] = field(default_factory=list)


def backfill(conn: Connection, dump: pd.DataFrame) -> BackfillResult:
    """Fill puzzle_solution and mate_in for the bank's mate puzzles from `dump` (the mate rows
    for their ids). Returns counts by outcome and the puzzles that couldn't be filled."""
    result = BackfillResult()
    counts, problems = result.counts, result.problems
    by_id = dump.set_index("PuzzleId") if len(dump) else None
    for r in bank_mate_puzzles(conn):
        counts["mate puzzles in the bank"] += 1
        if by_id is None or r.source_ref not in by_id.index:
            counts["missing from the dump"] += 1
            problems.append(f"{r.source_ref}: not in the dump")
            continue
        row = by_id.loc[r.source_ref]
        try:
            line = parse_line(row["FEN"], row["Moves"], mate_tag(r.puzzle_themes))
        except InvalidSolution as e:
            counts["invalid line, skipped"] += 1
            problems.append(f"{r.source_ref}: {e}")
            continue
        if line.fen_key != r.fen_key:
            counts["position differs from the bank, skipped"] += 1
            problems.append(f"{r.source_ref}: the dump's position differs from the bank's")
            continue
        if r.puzzle_solution == line.solution and r.mate_in == line.mate_in:
            counts["already filled"] += 1
            continue
        conn.execute(
            update(position_sources)
            .where(position_sources.c.id == r.id)
            .values(puzzle_solution=line.solution, mate_in=line.mate_in)
        )
        counts["filled"] += 1
        counts[f"filled: level {level_of(line.mate_in)}"] += 1
    return result


def backfill_report(result: BackfillResult) -> str:
    counts = result.counts
    order = [
        "mate puzzles in the bank",
        "filled",
        *(f"filled: level {n}" for n in LEVELS),
        "already filled",
        "missing from the dump",
        "invalid line, skipped",
        "position differs from the bank, skipped",
    ]
    lines = [f"{k}: {counts[k]:,}" for k in order if counts[k] or k in order[:2]]
    if result.problems:
        lines += ["", "Problems (FLAG):", *(f"  {p}" for p in result.problems)]
    return "\n".join(lines).replace("level 5:", "level 5+:")


# ---------------------------------------------------------------- import (checkmate mode only)


@dataclass(frozen=True)
class ImportSettings:
    # PLACEHOLDER (open question "how many puzzles to import per level"): config.yaml
    # mate_mode.import_per_level. None means every candidate ("all").
    per_level: dict[int, int | None]
    seed: int
    min_nb_plays: int  # the main bank's quality filter (puzzles: section), spec §6
    min_popularity: int
    spare: int = 200  # extra candidates kept per level in case some lines are invalid

    @classmethod
    def from_config(cls, cfg: dict | None = None) -> ImportSettings:
        cfg = cfg if cfg is not None else load_config()
        m, p = cfg["mate_mode"], cfg["puzzles"]
        per_level = {}
        for level in LEVELS:
            value = m["import_per_level"][level]
            per_level[level] = None if str(value).lower() == "all" else int(value)
        return cls(per_level, int(m["seed"]), int(p["min_nb_plays"]), int(p["min_popularity"]))

    def cap(self, level: int) -> int | None:
        quota = self.per_level[level]
        return None if quota is None else quota + self.spare


@dataclass
class Candidates:
    rows: pd.DataFrame  # kept candidates with `level` and `rank` columns
    available: Counter  # every candidate per level, before trimming


def bank_puzzle_ids(conn: Connection) -> set[str]:
    """Lichess ids of the main bank's puzzles. The import skips them (§5). `mate_puzzle` rows
    are not skipped, so a second run draws the same sample and changes nothing."""
    return set(
        conn.execute(
            select(position_sources.c.source_ref).where(position_sources.c.source == "puzzle")
        ).scalars()
    )


def draw_rank(ids: pd.Series, seed: int) -> pd.Series:
    """A seeded random order: a keyed hash of each puzzle id. The same seed gives the same order
    on any machine, and a puzzle's place doesn't depend on which other rows are read."""
    key = f"{seed:016d}"[-16:]
    return pd.util.hash_pandas_object(ids, index=False, hash_key=key)


def import_candidates(
    chunks: Iterable[pd.DataFrame], settings: ImportSettings, exclude: set[str]
) -> Candidates:
    """Quality-filtered mate rows not in `exclude`. Per level only the first `cap` in the seeded
    order are kept, so memory stays small while the whole dump streams past."""
    pool = pd.DataFrame()
    available: Counter = Counter()
    for c in chunks:
        c = c[
            (c["NbPlays"] >= settings.min_nb_plays) & (c["Popularity"] >= settings.min_popularity)
        ]
        level = c["Themes"].fillna("").str.extract(r"\bmateIn([1-5])\b", expand=False)
        c = c[level.notna() & ~c["PuzzleId"].isin(exclude)].copy()
        if c.empty:
            continue
        c["level"] = level[c.index].astype(int)
        c["rank"] = draw_rank(c["PuzzleId"], settings.seed)
        available.update(c["level"].value_counts().to_dict())
        pool = pd.concat([pool, c], ignore_index=True).sort_values(["rank", "PuzzleId"])
        pool = pd.concat(
            [
                g if settings.cap(lvl) is None else g.head(settings.cap(lvl))
                for lvl, g in pool.groupby("level", sort=True)
            ],
            ignore_index=True,
        )
    return Candidates(pool, available)


@dataclass
class Chosen:
    puzzles: list[tuple]  # (dump row, MateLine), by level then seeded order
    per_level: Counter = field(default_factory=Counter)
    invalid: Counter = field(default_factory=Counter)
    problems: list[str] = field(default_factory=list)


def choose(cands: Candidates, settings: ImportSettings) -> Chosen:
    """Walk each level in the seeded order, keeping valid lines until the level's quota is met."""
    chosen = Chosen([])
    for level in LEVELS:
        quota = settings.per_level[level]
        rows = cands.rows[cands.rows["level"] == level].sort_values(["rank", "PuzzleId"])
        for r in rows.itertuples(index=False):
            if quota is not None and chosen.per_level[level] >= quota:
                break
            try:
                line = parse_line(r.FEN, r.Moves, level)
            except InvalidSolution as e:
                chosen.invalid[level] += 1
                chosen.problems.append(f"{r.PuzzleId}: {e}")
                continue
            chosen.puzzles.append((r, line))
            chosen.per_level[level] += 1
        if quota is not None and chosen.per_level[level] < min(quota, cands.available[level]):
            chosen.problems.append(
                f"level {level}: only {chosen.per_level[level]:,} of {quota:,} valid "
                f"(raise ImportSettings.spare)"
            )
    return chosen


def write_mate_puzzles(
    conn: Connection, chosen: Chosen, phase_settings: PhaseSettings | None = None
) -> Counter:
    """Upsert the chosen puzzles as `mate_puzzle` sources. A position already in the bank keeps
    its row (and any scores, phase and names); the puzzle only adds its source row."""
    phase_settings = phase_settings or PhaseSettings.from_config()
    new_positions: dict[str, dict] = {}
    sources = []
    for r, line in chosen.puzzles:
        board = line.board
        new_positions.setdefault(
            line.fen_key,
            {
                "fen": board.fen(en_passant="legal"),
                "fen_key": line.fen_key,
                "side_to_move": "w" if board.turn == chess.WHITE else "b",
                "phase": label_phase(board, from_named_line=False, settings=phase_settings),
            },
        )
        sources.append(
            {
                "fen_key": line.fen_key,
                "source": "mate_puzzle",
                "source_ref": r.PuzzleId,
                "fullmove_number": board.fullmove_number,
                "moves_to_position": [line.opponent_san],
                "puzzle_rating": int(r.Rating),
                "puzzle_themes": str(r.Themes).split(),
                "puzzle_popularity": int(r.Popularity),
                "puzzle_nb_plays": int(r.NbPlays),
                "puzzle_opening_tags": split_tags(r.OpeningTags),
                "puzzle_solution": line.solution,
                "mate_in": line.mate_in,
            }
        )
    counts: Counter = Counter(sources=len(sources), positions=len(new_positions))
    rows = list(new_positions.values())
    for i in range(0, len(rows), CHUNK):
        stmt = insert(positions).values(rows[i : i + CHUNK]).on_conflict_do_nothing()
        counts["new positions"] += len(conn.execute(stmt.returning(positions.c.id)).all())
    ids: dict[str, int] = {}
    keys = list(new_positions)
    for i in range(0, len(keys), CHUNK):
        ids |= dict(
            conn.execute(
                select(positions.c.fen_key, positions.c.id).where(
                    positions.c.fen_key.in_(keys[i : i + CHUNK])
                )
            ).all()
        )
    for s in sources:
        s["position_id"] = ids[s.pop("fen_key")]
    updatable = [c for c in sources[0] if c not in ("source", "source_ref")] if sources else []
    for i in range(0, len(sources), CHUNK):
        stmt = insert(position_sources).values(sources[i : i + CHUNK])
        stmt = stmt.on_conflict_do_update(
            index_elements=[position_sources.c.source, position_sources.c.source_ref],
            set_={c: stmt.excluded[c] for c in updatable},
        )
        conn.execute(stmt)
    counts["linked to existing positions"] = counts["positions"] - counts["new positions"]
    return counts


def import_report(
    settings: ImportSettings, cands: Candidates, chosen: Chosen, counts: Counter
) -> str:
    lines = [
        f"Mate puzzles after the quality filter, not already in the bank (seed {settings.seed}):",
        f"  {'level':<6} {'available':>10} {'quota':>7} {'imported':>9} {'invalid':>8}",
    ]
    for level in LEVELS:
        quota = settings.per_level[level]
        name = f"{level}+" if level == TOP_LEVEL else str(level)
        shown = "all" if quota is None else f"{quota:,}"
        lines.append(
            f"  {name:<6} {cands.available[level]:>10,} {shown:>7}"
            f" {chosen.per_level[level]:>9,} {chosen.invalid[level]:>8,}"
        )
    lines += [
        "",
        f"Wrote {counts['sources']:,} mate_puzzle sources on {counts['positions']:,} positions: "
        f"{counts['new positions']:,} new, {counts['linked to existing positions']:,} already in "
        "the bank (linked, or written by an earlier run).",
    ]
    if chosen.problems:
        lines += ["", "Problems (FLAG):", *(f"  {p}" for p in chosen.problems[:50])]
        if len(chosen.problems) > 50:
            lines.append(f"  … and {len(chosen.problems) - 50:,} more")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("backfill", help="fill solution lines for the bank's mate puzzles")
    sub.add_parser("import", help="import new mate puzzles for checkmate mode only")
    args = parser.parse_args()

    path = puzzles_path()
    if not path.exists():
        raise SystemExit(f"Missing {path}. Run: uv run python scripts/get_puzzles.py")
    if args.command == "backfill":
        with get_engine().begin() as conn:
            ids = {r.source_ref for r in bank_mate_puzzles(conn)}
            result = backfill(conn, mate_rows(read_chunks(path), ids))
        print(backfill_report(result))
    elif args.command == "import":
        settings = ImportSettings.from_config()
        with get_engine().begin() as conn:
            cands = import_candidates(read_chunks(path), settings, bank_puzzle_ids(conn))
            chosen = choose(cands, settings)
            counts = write_mate_puzzles(conn, chosen)
        print(import_report(settings, cands, chosen, counts))


if __name__ == "__main__":
    main()
