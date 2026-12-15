"""Supports par réseau : les réseaux et formats pour lesquels un fichier est fait.

`fichiers.cibles` : une liste de « réseau:format » (« tiktok:video », « instagram:reel ») ;
vide pour un support valable partout, ce que deviennent les fichiers déjà déposés.

Révision : 0016
Précédente : 0015
Créée le : 2026-12-15 17:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0016"
down_revision: str | None = "0015"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "fichiers",
        sa.Column(
            "cibles",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default="[]",
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_column("fichiers", "cibles")
