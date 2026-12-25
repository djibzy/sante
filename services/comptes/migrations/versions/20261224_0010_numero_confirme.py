"""Numéro confirmé : date de la preuve, et code qui porte le numéro à confirmer.

Révision : 0010
Précédente : 0009
Créée le : 2026-12-24 22:28:00.761238
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0010"
down_revision: str | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _objets(liste: str) -> None:
    nom = op.f("ck_codes_verification_objet_valide")
    op.drop_constraint(nom, "codes_verification", type_="check")
    op.create_check_constraint(nom, "codes_verification", f"objet IN ({liste})")


def upgrade() -> None:
    _objets("'mot_de_passe', 'telegram', 'numero'")
    op.add_column("codes_verification", sa.Column("telephone", sa.String(length=20), nullable=True))
    op.add_column(
        "utilisateurs", sa.Column("telephone_verifie_le", sa.DateTime(timezone=True), nullable=True)
    )


def downgrade() -> None:
    op.execute("DELETE FROM codes_verification WHERE objet = 'numero'")
    _objets("'mot_de_passe', 'telegram'")
    op.drop_column("utilisateurs", "telephone_verifie_le")
    op.drop_column("codes_verification", "telephone")
