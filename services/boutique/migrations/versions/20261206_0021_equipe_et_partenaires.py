"""Équipe et partenaires : les personnes ajoutées par la gestion (gestion, atelier, ateliers
extérieurs de couture ou d'impression) et la personne à qui une commande est confiée.

Révision : 0021
Précédente : 0020
Créée le : 2026-12-06 18:40:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0021"
down_revision: str | None = "0020"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "membres_equipe",
        sa.Column("compte_id", sa.Uuid(), nullable=False),
        sa.Column("nom", sa.String(length=120), nullable=False),
        sa.Column("telephone", sa.String(length=20), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column("metier", sa.String(length=20), nullable=True),
        sa.Column("est_actif", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "cree_le", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "modifie_le", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint(
            "role IN ('gestion', 'atelier', 'partenaire')",
            name=op.f("ck_membres_equipe_role_valide"),
        ),
        sa.CheckConstraint(
            "metier IS NULL OR metier IN ('couture', 'impression', 'broderie', 'autre')",
            name=op.f("ck_membres_equipe_metier_valide"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_membres_equipe")),
        sa.UniqueConstraint("compte_id", name=op.f("uq_membres_equipe_compte_id")),
    )
    op.add_column("commandes", sa.Column("confiee_a_id", sa.Uuid(), nullable=True))
    op.create_index(op.f("ix_commandes_confiee_a_id"), "commandes", ["confiee_a_id"], unique=False)
    op.create_foreign_key(
        op.f("fk_commandes_confiee_a_id_membres_equipe"),
        "commandes",
        "membres_equipe",
        ["confiee_a_id"],
        ["id"],
    )


def downgrade() -> None:
    op.drop_constraint(
        op.f("fk_commandes_confiee_a_id_membres_equipe"), "commandes", type_="foreignkey"
    )
    op.drop_index(op.f("ix_commandes_confiee_a_id"), table_name="commandes")
    op.drop_column("commandes", "confiee_a_id")
    op.drop_table("membres_equipe")
