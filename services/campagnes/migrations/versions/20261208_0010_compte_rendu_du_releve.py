"""Compte rendu du relevé : quelques mots du bénévole sur sa publication (200 caractères).

Les relevés existants reçoivent un compte rendu vide : ils restent valides.

Révision : 0010
Précédente : 0009
Créée le : 2026-12-08 10:40:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0010"
down_revision: str | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "releves_digitaux",
        sa.Column("compte_rendu", sa.String(length=200), server_default="", nullable=False),
    )


def downgrade() -> None:
    op.drop_column("releves_digitaux", "compte_rendu")
