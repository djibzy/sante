"""Kit de publication : une légende par réseau et les comptes à identifier.

`contenus.legendes` : la légende adaptée à un réseau (« tiktok » → un texte plus court).
`contenus.comptes` : les comptes publics à identifier, pour tous les réseaux (« tous ») ou un seul.
Les deux font partie du texte validé : les changer crée une nouvelle version.

Révision : 0021
Précédente : 0020
Créée le : 2026-12-17 20:30:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0021"
down_revision: str | None = "0020"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "contenus",
        sa.Column(
            "legendes", postgresql.JSONB(astext_type=sa.Text()), server_default="{}", nullable=False
        ),
    )
    op.add_column(
        "contenus",
        sa.Column(
            "comptes", postgresql.JSONB(astext_type=sa.Text()), server_default="{}", nullable=False
        ),
    )


def downgrade() -> None:
    op.drop_column("contenus", "comptes")
    op.drop_column("contenus", "legendes")
