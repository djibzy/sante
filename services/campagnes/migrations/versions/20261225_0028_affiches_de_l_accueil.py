"""Les publications de la page d'accueil, avec leur image publique.

Révision : 0028
Précédente : 0027
Créée le : 2026-12-25 16:47:32
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0028"
down_revision: str | None = "0027"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "affiches",
        sa.Column("genre", sa.String(length=12), nullable=False),
        sa.Column("titre", sa.String(length=200), nullable=False),
        sa.Column("texte", sa.String(length=600), nullable=False),
        sa.Column("lien", sa.String(length=1500), nullable=False),
        sa.Column("libelle_lien", sa.String(length=40), nullable=False),
        sa.Column("visible", sa.Boolean(), nullable=False),
        sa.Column("debut_le", sa.Date(), nullable=False),
        sa.Column("jusqu_au", sa.Date(), nullable=True),
        sa.Column("image", sa.LargeBinary(), nullable=True),
        sa.Column("image_version", sa.Integer(), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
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
            "genre IN ('banniere', 'publication', 'publicite')",
            name=op.f("ck_affiches_genre_valide"),
        ),
        sa.CheckConstraint(
            "jusqu_au IS NULL OR debut_le <= jusqu_au", name=op.f("ck_affiches_dates_dans_l_ordre")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_affiches")),
    )


def downgrade() -> None:
    op.drop_table("affiches")
