"""Demandes de tenue vue en photo : objet « tenue » et photo privée jointe.

Révision : 0032
Précédente : 0031
Créée le : 2026-12-23 02:30:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0032"
down_revision: str | None = "0031"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

CONTRAINTE = "ck_demandes_contact_objet_valide"


def upgrade() -> None:
    op.add_column("demandes_contact", sa.Column("photo", sa.String(length=80), nullable=True))
    op.drop_constraint(op.f(CONTRAINTE), "demandes_contact", type_="check")
    op.create_check_constraint(
        op.f(CONTRAINTE),
        "demandes_contact",
        "objet IN ('question', 'commande', 'structure', 'partenariat', 'tenue', 'autre')",
    )


def downgrade() -> None:
    # L'ancienne contrainte ne connaît pas « tenue » : ces demandes redeviennent « autre ».
    op.execute("UPDATE demandes_contact SET objet = 'autre' WHERE objet = 'tenue'")
    op.drop_constraint(op.f(CONTRAINTE), "demandes_contact", type_="check")
    op.create_check_constraint(
        op.f(CONTRAINTE),
        "demandes_contact",
        "objet IN ('question', 'commande', 'structure', 'partenariat', 'autre')",
    )
    op.drop_column("demandes_contact", "photo")
