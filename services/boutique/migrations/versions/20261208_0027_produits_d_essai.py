"""Produits d'essai : catalogue vu par le seul propriétaire en mode aperçu.

Révision : 0027
Précédente : 0026
Créée le : 2026-12-08 15:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0027"
down_revision: str | None = "0026"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "produits",
        sa.Column("est_essai", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.create_index(op.f("ix_produits_est_essai"), "produits", ["est_essai"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_produits_est_essai"), table_name="produits")
    op.drop_column("produits", "est_essai")
