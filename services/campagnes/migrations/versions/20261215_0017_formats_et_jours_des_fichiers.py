"""Formats et jours des fichiers : de quoi proposer les réseaux et ranger par jour.

`fichiers.largeur` et `fichiers.hauteur` : les dimensions mesurées au dépôt (vides pour un PDF,
un son, et les fichiers déjà déposés, que le rattrapage mesure sur le disque).
`fichiers.jour` : le jour de publication prévu, lu dans le dossier déposé ou choisi.

Révision : 0017
Précédente : 0016
Créée le : 2026-12-15 20:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0017"
down_revision: str | None = "0016"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("fichiers", sa.Column("largeur", sa.Integer(), nullable=True))
    op.add_column("fichiers", sa.Column("hauteur", sa.Integer(), nullable=True))
    op.add_column("fichiers", sa.Column("jour", sa.Date(), nullable=True))


def downgrade() -> None:
    op.drop_column("fichiers", "jour")
    op.drop_column("fichiers", "hauteur")
    op.drop_column("fichiers", "largeur")
