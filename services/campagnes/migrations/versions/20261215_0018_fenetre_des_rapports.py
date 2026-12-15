"""Fenêtre des rapports : jusqu'à quand un bénévole envoie la preuve d'une mission digitale.

`plans_digitaux.rapports_jusquau` : vide pour les plans existants, qui prennent la règle par
défaut (fin du jour de la mission, plus trois jours).

Révision : 0018
Précédente : 0017
Créée le : 2026-12-15 22:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0018"
down_revision: str | None = "0017"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "plans_digitaux",
        sa.Column("rapports_jusquau", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("plans_digitaux", "rapports_jusquau")
