"""Identité de la campagne (slogan, couleur, logo, signataire des attestations) et attestations
remises : un numéro par bénévole et par campagne, vérifiable en ligne.

Les campagnes existantes gardent tout : les nouvelles colonnes partent vides (couleur et
présentation de l'organisation, pas de logo).

Révision : 0008
Précédente : 0007
Créée le : 2026-12-06 19:01:51.999164
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "attestations",
        sa.Column("numero", sa.String(length=24), nullable=False),
        sa.Column("campagne_id", sa.Uuid(), nullable=False),
        sa.Column("profil_id", sa.Uuid(), nullable=True),
        sa.Column("titulaire", sa.String(length=241), nullable=False),
        sa.Column("premiere_le", sa.Date(), nullable=False),
        sa.Column("emise_le", sa.Date(), nullable=False),
        sa.Column("emissions", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["campagne_id"],
            ["campagnes.id"],
            name=op.f("fk_attestations_campagne_id_campagnes"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["profil_id"],
            ["profils.id"],
            name=op.f("fk_attestations_profil_id_profils"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_attestations")),
        sa.UniqueConstraint("campagne_id", "profil_id", name="uq_attestations_campagne_profil"),
        sa.UniqueConstraint("numero", name=op.f("uq_attestations_numero")),
    )
    op.create_index("ix_attestations_profil", "attestations", ["profil_id"], unique=False)
    for colonne in (
        sa.Column("slogan", sa.String(length=120), server_default="", nullable=False),
        sa.Column("couleur", sa.String(length=7), server_default="", nullable=False),
        sa.Column("logo_id", sa.Uuid(), nullable=True),
        sa.Column("signataire_nom", sa.String(length=120), server_default="", nullable=False),
        sa.Column("signataire_fonction", sa.String(length=100), server_default="", nullable=False),
    ):
        op.add_column("campagnes", colonne)


def downgrade() -> None:
    for colonne in ("signataire_fonction", "signataire_nom", "logo_id", "couleur", "slogan"):
        op.drop_column("campagnes", colonne)
    op.drop_index("ix_attestations_profil", table_name="attestations")
    op.drop_table("attestations")
