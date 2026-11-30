"""Conservation : date d'effacement des données nominatives d'une campagne, et bilan figé.

Générée par Alembic puis relue : deux colonnes facultatives, rien d'autre.

Révision : 0002
Précédente : 0001
Créée le : 2026-11-30 02:18:11.071037
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "campagnes", sa.Column("nominatif_efface_le", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        "campagnes",
        sa.Column("bilan_fige", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("campagnes", "bilan_fige")
    op.drop_column("campagnes", "nominatif_efface_le")
