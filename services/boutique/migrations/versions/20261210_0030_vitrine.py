"""Vitrine : conseils écrits par l'équipe, structures clientes (« Ils nous font confiance ») et
bannières de promotion de nos propres offres.

Révision : 0030
Précédente : 0029
Créée le : 2026-12-10 02:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0030"
down_revision: str | None = "0029"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "conseils",
        sa.Column("slug", sa.String(length=140), nullable=False),
        sa.Column("titre", sa.String(length=120), nullable=False),
        sa.Column("resume", sa.String(length=300), nullable=False),
        sa.Column("corps", sa.Text(), nullable=False),
        sa.Column("image", sa.String(length=300), nullable=True),
        sa.Column("publie_le", sa.DateTime(timezone=True), nullable=True),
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
        sa.PrimaryKeyConstraint("id", name=op.f("pk_conseils")),
        sa.UniqueConstraint("slug", name=op.f("uq_conseils_slug")),
    )
    op.create_table(
        "structures_clientes",
        sa.Column("nom", sa.String(length=120), nullable=False),
        sa.Column("ville", sa.String(length=60), nullable=True),
        sa.Column("logo", sa.String(length=300), nullable=True),
        sa.Column("position", sa.Integer(), server_default="0", nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_structures_clientes")),
    )
    op.create_table(
        "bannieres",
        sa.Column("titre", sa.String(length=120), nullable=False),
        sa.Column("lien", sa.String(length=300), nullable=False),
        sa.Column("emplacement", sa.String(length=10), nullable=False),
        sa.Column("image", sa.String(length=300), nullable=True),
        sa.Column("debut", sa.Date(), nullable=True),
        sa.Column("fin", sa.Date(), nullable=True),
        sa.Column("position", sa.Integer(), server_default="0", nullable=False),
        sa.Column("est_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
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
        sa.CheckConstraint(
            "emplacement IN ('haut', 'cote')", name=op.f("ck_bannieres_emplacement_valide")
        ),
        sa.CheckConstraint(
            "fin IS NULL OR debut IS NULL OR fin >= debut", name=op.f("ck_bannieres_periode_valide")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_bannieres")),
    )


def downgrade() -> None:
    op.drop_table("bannieres")
    op.drop_table("structures_clientes")
    op.drop_table("conseils")
