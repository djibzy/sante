"""Compte rendu du relevé : quelques mots du bénévole sur sa publication (200 caractères).

Révision : 0008
Précédente : 0007
Créée le : 2026-12-04 12:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "releves_digitaux",
        sa.Column("compte_rendu", sa.String(length=200), server_default="", nullable=False),
    )


def downgrade() -> None:
    op.drop_column("releves_digitaux", "compte_rendu")
