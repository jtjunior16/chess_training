"""Store puzzle solution lines for checkmate mode (specs/mate_mode_spec.md §4, §5).

Adds to position_sources:
- puzzle_solution: the puzzle's moves after the opponent's first move, in UCI. They alternate
  player, defender, player…, and for a mate puzzle the last one gives checkmate.
- mate_in: N for a mate-in-N puzzle (NULL for every other source). It must match the solution:
  a mate in N has 2N - 1 moves.
- a partial index on mate_in, for picking checkmate-mode puzzles by level.
- 'mate_puzzle' as a source: puzzles imported for checkmate mode only (§5).

Both columns are nullable, so existing rows need nothing; `python -m chess_training.mate_puzzles
backfill` fills them for the bank's mate puzzles.

Downgrade drops the columns and the 'mate_puzzle' source. It fails while any 'mate_puzzle' rows
exist (the old source check rejects them), so they are never dropped silently: delete them first.

Table definitions in chess_training/db.py must match.

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-18
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLE = "position_sources"


def upgrade() -> None:
    op.add_column(TABLE, sa.Column("puzzle_solution", postgresql.ARRAY(sa.Text()), nullable=True))
    op.add_column(TABLE, sa.Column("mate_in", sa.SmallInteger(), nullable=True))
    op.create_check_constraint(
        "ck_position_sources_mate_in_matches_solution",
        TABLE,
        "mate_in IS NULL OR (mate_in >= 1 AND "
        "coalesce(array_length(puzzle_solution, 1), 0) = 2 * mate_in - 1)",
    )
    op.create_index(
        "ix_position_sources_mate_in",
        TABLE,
        ["mate_in"],
        postgresql_where=sa.text("mate_in IS NOT NULL"),
    )
    op.drop_constraint("ck_position_sources_source", TABLE, type_="check")
    op.create_check_constraint(
        "ck_position_sources_source", TABLE, "source IN ('opening', 'puzzle', 'mate_puzzle')"
    )


def downgrade() -> None:
    op.drop_constraint("ck_position_sources_source", TABLE, type_="check")
    op.create_check_constraint(
        "ck_position_sources_source", TABLE, "source IN ('opening', 'puzzle')"
    )
    op.drop_index("ix_position_sources_mate_in", table_name=TABLE)
    op.drop_constraint("ck_position_sources_mate_in_matches_solution", TABLE, type_="check")
    op.drop_column(TABLE, "mate_in")
    op.drop_column(TABLE, "puzzle_solution")
