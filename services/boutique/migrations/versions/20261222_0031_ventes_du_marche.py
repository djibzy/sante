"""Le stock de Bibou baisse quand un article se vend sur le marché.

Révision : 0031
Précédente : 0030
Créée le : 2026-12-22 17:30:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0031"
down_revision: str | None = "0030"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "mouvements_stock", sa.Column("vente_marche", sa.String(length=20), nullable=True)
    )
    op.create_index(op.f("ix_mouvements_stock_vente_marche"), "mouvements_stock", ["vente_marche"])


def downgrade() -> None:
    op.drop_index(op.f("ix_mouvements_stock_vente_marche"), table_name="mouvements_stock")
    op.drop_column("mouvements_stock", "vente_marche")
