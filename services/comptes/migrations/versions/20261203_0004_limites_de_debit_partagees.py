"""Limites de débit partagées : appels acceptés, par limite et par origine, dans la base du
service, pour que tous ses processus (et un service redémarré) voient les mêmes.

Révision : 0004
Précédente : 0003
Créée le : 2026-12-03 13:11:35.507001
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "limites_debit",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("nom", sa.String(length=40), nullable=False),
        sa.Column("cle", sa.String(length=80), nullable=False),
        sa.Column("instant", sa.Double(), nullable=False),
        sa.Column("expire", sa.Double(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_limites_debit")),
    )
    op.create_index(op.f("ix_limites_debit_expire"), "limites_debit", ["expire"], unique=False)
    op.create_index(
        "ix_limites_debit_origine", "limites_debit", ["nom", "cle", "instant"], unique=False
    )


def downgrade() -> None:
    op.drop_index("ix_limites_debit_origine", table_name="limites_debit")
    op.drop_index(op.f("ix_limites_debit_expire"), table_name="limites_debit")
    op.drop_table("limites_debit")
