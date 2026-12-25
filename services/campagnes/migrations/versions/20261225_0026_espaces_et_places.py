"""Les espaces d'un membre de la direction, et les places où un bénévole s'inscrit de lui-même.

Révision : 0026
Précédente : 0025
Créée le : 2026-12-25 10:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0026"
down_revision: str | None = "0025"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Vide : tous les espaces. Les accès déjà donnés gardent donc tout ce qu'ils avaient.
    op.add_column(
        "membres",
        sa.Column(
            "espaces",
            postgresql.ARRAY(sa.String(length=16)),
            server_default="{}",
            nullable=False,
        ),
    )
    op.add_column("activites", sa.Column("places", sa.Integer(), nullable=True))


def downgrade() -> None:
    op.drop_column("activites", "places")
    op.drop_column("membres", "espaces")
