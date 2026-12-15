"""Vidéos et miniatures : une miniature suit sa vidéo ; la date de clôture d'une campagne.

`fichiers.miniature_de` rattache une image à la vidéo dont elle est la miniature (effacée avec
elle). `campagnes.cloturee_le` date la dernière clôture : les vidéos s'effacent un jour après.
Les campagnes déjà clôturées ou archivées prennent la date de la migration : leurs vidéos
partiront au premier entretien qui suit le délai.

Révision : 0015
Précédente : 0014
Créée le : 2026-12-15 12:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0015"
down_revision: str | None = "0014"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("fichiers", sa.Column("miniature_de", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        op.f("fk_fichiers_miniature_de_fichiers"),
        "fichiers",
        "fichiers",
        ["miniature_de"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_index("ix_fichiers_miniature_de", "fichiers", ["miniature_de"], unique=False)
    op.add_column("campagnes", sa.Column("cloturee_le", sa.DateTime(timezone=True), nullable=True))
    op.execute("UPDATE campagnes SET cloturee_le = now() WHERE cycle IN ('cloturee', 'archivee')")


def downgrade() -> None:
    op.drop_column("campagnes", "cloturee_le")
    op.drop_index("ix_fichiers_miniature_de", table_name="fichiers")
    op.drop_constraint(op.f("fk_fichiers_miniature_de_fichiers"), "fichiers", type_="foreignkey")
    op.drop_column("fichiers", "miniature_de")
