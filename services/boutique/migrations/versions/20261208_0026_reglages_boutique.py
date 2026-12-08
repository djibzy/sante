"""Réglages de la boutique changés par le propriétaire (numéro WhatsApp).

Révision : 0026
Précédente : 0025
Créée le : 2026-12-08 10:40:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0026"
down_revision: str | None = "0025"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "reglages_boutique",
        sa.Column("cle", sa.String(length=40), nullable=False),
        sa.Column("valeur", sa.String(length=200), nullable=True),
        sa.Column(
            "modifie_le",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("cle", name=op.f("pk_reglages_boutique")),
    )


def downgrade() -> None:
    op.drop_table("reglages_boutique")
