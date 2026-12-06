"""Logos des clients (impression à la demande) : sur chaque ligne de commande et chaque ordre
de fabrication, le fichier privé du logo et son emplacement sur la tenue.

Révision : 0019
Précédente : 0018
Créée le : 2026-12-06 17:50:53.418245
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0019"
down_revision: str | None = "0018"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("lignes_commande", sa.Column("logo", sa.String(length=60), nullable=True))
    op.add_column(
        "lignes_commande", sa.Column("emplacement_logo", sa.String(length=20), nullable=True)
    )
    op.add_column("ordres_fabrication", sa.Column("logo", sa.String(length=60), nullable=True))
    op.add_column(
        "ordres_fabrication", sa.Column("emplacement_logo", sa.String(length=20), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("ordres_fabrication", "emplacement_logo")
    op.drop_column("ordres_fabrication", "logo")
    op.drop_column("lignes_commande", "emplacement_logo")
    op.drop_column("lignes_commande", "logo")
