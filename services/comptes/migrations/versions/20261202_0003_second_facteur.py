"""Second facteur de connexion (application d'authentification) : secret partagé, date
d'activation et dernier pas accepté sur le compte ; marque « second facteur » sur une session.

Révision : 0003
Précédente : 0002
Créée le : 2026-12-02 01:49:16.104714
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "jetons_rafraichissement",
        sa.Column("second_facteur", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )
    op.add_column(
        "utilisateurs", sa.Column("second_facteur_secret", sa.String(length=64), nullable=True)
    )
    op.add_column(
        "utilisateurs",
        sa.Column("second_facteur_actif_le", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column("utilisateurs", sa.Column("second_facteur_pas", sa.Integer(), nullable=True))


def downgrade() -> None:
    op.drop_column("utilisateurs", "second_facteur_pas")
    op.drop_column("utilisateurs", "second_facteur_actif_le")
    op.drop_column("utilisateurs", "second_facteur_secret")
    op.drop_column("jetons_rafraichissement", "second_facteur")
