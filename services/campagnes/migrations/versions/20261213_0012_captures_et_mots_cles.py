"""Capture d'écran jointe au relevé, et mots-clés d'un contenu.

Le relevé reçoit l'identifiant de rangement et l'extension de sa capture ; les relevés existants
n'en ont pas et restent valides. Le contenu reçoit ses mots-clés (vides pour les contenus
existants, dont la version validée ne change pas).

Révision : 0012
Précédente : 0011
Créée le : 2026-12-13 17:30:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0012"
down_revision: str | None = "0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "contenus",
        sa.Column("mots_cles", sa.String(length=200), server_default="", nullable=False),
    )
    op.add_column("releves_digitaux", sa.Column("capture_id", sa.Uuid()))
    op.add_column(
        "releves_digitaux",
        sa.Column("capture_extension", sa.String(length=5), server_default="", nullable=False),
    )


def downgrade() -> None:
    op.drop_column("releves_digitaux", "capture_extension")
    op.drop_column("releves_digitaux", "capture_id")
    op.drop_column("contenus", "mots_cles")
