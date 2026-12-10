"""Fin des promotions : dernier jour du prix barré, après lequel le prix normal revient.

Révision : 0029
Précédente : 0028
Créée le : 2026-12-10 01:23:55
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0029"
down_revision: str | None = "0028"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("produits", sa.Column("promo_jusqu_au", sa.Date(), nullable=True))
    op.create_check_constraint(
        op.f("ck_produits_fin_de_promo_coherente"),
        "produits",
        "promo_jusqu_au IS NULL OR prix_avant_promo IS NOT NULL",
    )


def downgrade() -> None:
    op.drop_constraint(op.f("ck_produits_fin_de_promo_coherente"), "produits", type_="check")
    op.drop_column("produits", "promo_jusqu_au")
