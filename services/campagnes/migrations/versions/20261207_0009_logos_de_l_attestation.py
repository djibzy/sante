"""Logos de l'attestation : la structure qui porte la campagne, le symbole du thème et les
partenaires (après leur accord écrit), en plus du logo de la campagne.

Une nouvelle table, vide au départ : les campagnes existantes et leurs attestations restent
telles quelles.

Révision : 0009
Précédente : 0008
Créée le : 2026-12-07 00:58:01.915075
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "logos_attestation",
        sa.Column("campagne_id", sa.Uuid(), nullable=False),
        sa.Column("fichier_id", sa.Uuid(), nullable=False),
        sa.Column("role", sa.String(length=12), nullable=False),
        sa.Column("nom", sa.String(length=120), nullable=False),
        sa.Column("accord", sa.String(length=200), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "role IN ('porteur', 'theme', 'partenaire')",
            name=op.f("ck_logos_attestation_role_valide"),
        ),
        sa.ForeignKeyConstraint(
            ["campagne_id"],
            ["campagnes.id"],
            name=op.f("fk_logos_attestation_campagne_id_campagnes"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_logos_attestation")),
    )
    op.create_index(
        "ix_logos_attestation_campagne",
        "logos_attestation",
        ["campagne_id", "position"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_logos_attestation_campagne", table_name="logos_attestation")
    op.drop_table("logos_attestation")
