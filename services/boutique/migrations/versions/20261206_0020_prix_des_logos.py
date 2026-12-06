"""Prix d'un logo du client par pièce et par emplacement, réglé par la gestion (vide : confirmé
au téléphone).

Révision : 0020
Précédente : 0019
Créée le : 2026-12-06 19:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0020"
down_revision: str | None = "0019"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "prix_logos",
        sa.Column("emplacement", sa.String(length=20), nullable=False),
        sa.Column("prix", sa.Integer(), nullable=True),
        sa.Column(
            "modifie_le", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint("prix IS NULL OR prix >= 0", name=op.f("ck_prix_logos_prix_positif")),
        sa.PrimaryKeyConstraint("emplacement", name=op.f("pk_prix_logos")),
    )


def downgrade() -> None:
    op.drop_table("prix_logos")
