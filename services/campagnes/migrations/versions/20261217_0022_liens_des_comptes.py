"""Le lien du compte de la structure, réseau par réseau.

`contenus.liens_comptes` : « facebook » → le lien de la page Facebook, « whatsapp » → celui de la
chaîne. Seuls les bénévoles de ce réseau le reçoivent. Il fait partie du texte validé : le changer
crée une nouvelle version.

Révision : 0022
Précédente : 0021
Créée le : 2026-12-17 21:30:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0022"
down_revision: str | None = "0021"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "contenus",
        sa.Column(
            "liens_comptes",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default="{}",
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_column("contenus", "liens_comptes")
