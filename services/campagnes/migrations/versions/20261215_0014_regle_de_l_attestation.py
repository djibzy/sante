"""Règle de l'attestation et campagne rémunérée.

Quatre colonnes neuves sur `campagnes` : le nombre de jours de participation qui débloque
l'attestation (1 par défaut : la règle d'avant, une première mission tenue suffit), le moment où
elle s'ouvre au téléchargement (dès le seuil, par défaut ; à la fin de la campagne ; ou quand la
coordination l'ouvre), la date de cette ouverture manuelle, et si la campagne est rémunérée.
Les campagnes existantes gardent leur comportement.

Révision : 0014
Précédente : 0013
Créée le : 2026-12-15 11:30:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0014"
down_revision: str | None = "0013"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "campagnes",
        sa.Column(
            "attestation_jours_requis", sa.SmallInteger(), server_default="1", nullable=False
        ),
    )
    op.add_column(
        "campagnes",
        sa.Column(
            "attestation_ouverture",
            sa.String(length=12),
            server_default="automatique",
            nullable=False,
        ),
    )
    op.add_column(
        "campagnes",
        sa.Column("attestation_ouverte_le", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "campagnes",
        sa.Column("remuneree", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.create_check_constraint(
        op.f("ck_campagnes_ouverture"),
        "campagnes",
        "attestation_ouverture IN ('automatique', 'fin', 'manuelle')",
    )
    op.create_check_constraint(
        op.f("ck_campagnes_jours_requis"),
        "campagnes",
        "attestation_jours_requis BETWEEN 1 AND 366",
    )


def downgrade() -> None:
    op.drop_constraint(op.f("ck_campagnes_jours_requis"), "campagnes", type_="check")
    op.drop_constraint(op.f("ck_campagnes_ouverture"), "campagnes", type_="check")
    op.drop_column("campagnes", "remuneree")
    op.drop_column("campagnes", "attestation_ouverte_le")
    op.drop_column("campagnes", "attestation_ouverture")
    op.drop_column("campagnes", "attestation_jours_requis")
