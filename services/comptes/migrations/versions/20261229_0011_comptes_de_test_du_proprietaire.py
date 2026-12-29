"""Comptes de test du propriétaire (mode test du bot).

Révision : 0011
Précédente : 0010
Créée le : 2026-12-29 00:24:54.101101
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0011"
down_revision: str | None = "0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "comptes_essai",
        sa.Column("utilisateur_id", sa.Uuid(), nullable=False),
        sa.Column("proprietaire_id", sa.Uuid(), nullable=False),
        sa.Column("mode", sa.String(length=20), nullable=False),
        sa.Column(
            "cree_le", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["proprietaire_id"],
            ["utilisateurs.id"],
            name=op.f("fk_comptes_essai_proprietaire_id_utilisateurs"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["utilisateur_id"],
            ["utilisateurs.id"],
            name=op.f("fk_comptes_essai_utilisateur_id_utilisateurs"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_comptes_essai")),
        sa.UniqueConstraint("proprietaire_id", "mode", name="uq_comptes_essai_mode"),
        sa.UniqueConstraint("utilisateur_id", name=op.f("uq_comptes_essai_utilisateur_id")),
    )


def downgrade() -> None:
    op.drop_table("comptes_essai")
