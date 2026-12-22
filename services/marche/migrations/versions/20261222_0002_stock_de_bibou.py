"""Dire à Bibou ce que le marché a vendu de son catalogue.

Révision : 0002
Précédente : 0001
Créée le : 2026-12-22 17:30:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "lignes", sa.Column("cle_choix", sa.String(length=60), server_default="", nullable=False)
    )
    op.add_column(
        "sous_commandes",
        sa.Column("stock_a_dire", sa.Boolean(), server_default=sa.false(), nullable=False),
    )


def downgrade() -> None:
    op.drop_column("sous_commandes", "stock_a_dire")
    op.drop_column("lignes", "cle_choix")
