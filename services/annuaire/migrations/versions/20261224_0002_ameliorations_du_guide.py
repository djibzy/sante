"""Jours fériés, voix en bambara, fréquentation comptée par jour.

Révision : 0002
Précédente : 0001
Créée le : 2026-12-24 22:21:13.679968
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "compteurs",
        sa.Column("jour", sa.Date(), nullable=False),
        sa.Column("quoi", sa.String(length=20), nullable=False),
        sa.Column("cle", sa.String(length=20), nullable=False),
        sa.Column("commune", sa.String(length=20), nullable=False),
        sa.Column("nombre", sa.Integer(), nullable=False),
        sa.Column("sans_reponse", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_compteurs")),
        sa.UniqueConstraint("jour", "quoi", "cle", "commune", name="uq_compteurs_jour_cle"),
    )
    op.create_table(
        "jours_feries",
        sa.Column("jour", sa.Date(), nullable=False),
        sa.Column("nom", sa.String(length=80), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_jours_feries")),
        sa.UniqueConstraint("jour", name=op.f("uq_jours_feries_jour")),
    )
    op.create_table(
        "voix",
        sa.Column("service", sa.String(length=20), nullable=False),
        sa.Column("type_mime", sa.String(length=20), nullable=False),
        sa.Column("contenu", sa.LargeBinary(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "cree_le", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column(
            "modifie_le",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_voix")),
        sa.UniqueConstraint("service", name=op.f("uq_voix_service")),
    )
    op.add_column(
        "centres",
        sa.Column(
            "ferme_les_feries", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
    )


def downgrade() -> None:
    op.drop_column("centres", "ferme_les_feries")
    op.drop_table("voix")
    op.drop_table("jours_feries")
    op.drop_table("compteurs")
