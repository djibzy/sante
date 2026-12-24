"""Un seul mot-dièse par campagne, repris par le kit et par les publications.

Révision : 0025
Précédente : 0024
Créée le : 2026-12-24 22:40:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0025"
down_revision: str | None = "0024"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "campagnes",
        sa.Column("mot_diese", sa.String(length=60), server_default="", nullable=False),
    )


def downgrade() -> None:
    op.drop_column("campagnes", "mot_diese")
