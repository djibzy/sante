"""Les publications lues dans le fichier des légendes d'un dossier du jour (D53).

`contenus.publications` : chaque publication (réseau et format, titre, fichiers dans l'ordre,
texte à copier, consignes) ; `contenus.consignes_reseaux` : ce qui vaut pour tout un réseau.
Elles font partie du texte validé.

Révision : 0023
Précédente : 0022
Créée le : 2026-12-18 23:59:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0023"
down_revision: str | None = "0022"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "contenus",
        sa.Column(
            "publications",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default="[]",
            nullable=False,
        ),
    )
    op.add_column(
        "contenus",
        sa.Column(
            "consignes_reseaux",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default="{}",
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_column("contenus", "consignes_reseaux")
    op.drop_column("contenus", "publications")
