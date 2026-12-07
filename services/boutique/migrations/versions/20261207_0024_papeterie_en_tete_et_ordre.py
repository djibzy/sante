"""Papeterie : en-tête et numérotation des lignes, numéros d'Ordre vérifiés avant l'impression.

Révision : 0024
Précédente : 0023
Créée le : 2026-12-07 22:30:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0024"
down_revision: str | None = "0023"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("produits", sa.Column("en_tete", sa.String(length=20), nullable=True))
    op.add_column("produits", sa.Column("feuillets_numerotes", sa.Integer(), nullable=True))
    op.create_check_constraint(
        op.f("ck_produits_en_tete_valide"),
        "produits",
        "en_tete IS NULL OR en_tete IN ('structure', 'prescripteur')",
    )
    op.create_check_constraint(
        op.f("ck_produits_feuillets_valides"),
        "produits",
        "feuillets_numerotes IS NULL OR feuillets_numerotes BETWEEN 1 AND 10000",
    )
    op.add_column(
        "lignes_commande",
        sa.Column("en_tete", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.add_column("lignes_commande", sa.Column("numero_debut", sa.Integer(), nullable=True))
    op.add_column("lignes_commande", sa.Column("numero_fin", sa.Integer(), nullable=True))
    op.add_column(
        "commandes",
        sa.Column(
            "ordres_verifies",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default="[]",
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_column("commandes", "ordres_verifies")
    op.drop_column("lignes_commande", "numero_fin")
    op.drop_column("lignes_commande", "numero_debut")
    op.drop_column("lignes_commande", "en_tete")
    op.drop_constraint(op.f("ck_produits_feuillets_valides"), "produits", type_="check")
    op.drop_constraint(op.f("ck_produits_en_tete_valide"), "produits", type_="check")
    op.drop_column("produits", "feuillets_numerotes")
    op.drop_column("produits", "en_tete")
