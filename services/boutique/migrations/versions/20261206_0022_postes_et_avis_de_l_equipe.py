"""Postes de l'équipe et leurs autorisations, et avis de l'équipe sur une commande ou un devis.

Révision : 0022
Précédente : 0021
Créée le : 2026-12-06 20:31:25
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
    op.create_table(
        "postes_equipe",
        sa.Column("nom", sa.String(length=60), nullable=False),
        sa.Column("description", sa.String(length=300), nullable=True),
        sa.Column(
            "autorisations",
            postgresql.ARRAY(sa.String(length=30)),
            server_default="{}",
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "cree_le", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column(
            "modifie_le",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_postes_equipe")),
        sa.UniqueConstraint("nom", name=op.f("uq_postes_equipe_nom")),
    )
    op.create_table(
        "avis_equipe",
        sa.Column("commande_id", sa.Uuid(), nullable=False),
        sa.Column("auteur_id", sa.Uuid(), nullable=False),
        sa.Column("auteur_nom", sa.String(length=120), nullable=False),
        sa.Column("sens", sa.String(length=20), nullable=False),
        sa.Column("commentaire", sa.Text(), server_default="", nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "cree_le", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column(
            "modifie_le",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "sens IN ('favorable', 'a_revoir', 'defavorable')",
            name=op.f("ck_avis_equipe_sens_valide"),
        ),
        sa.ForeignKeyConstraint(
            ["commande_id"],
            ["commandes.id"],
            name=op.f("fk_avis_equipe_commande_id_commandes"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_avis_equipe")),
        sa.UniqueConstraint("commande_id", "auteur_id", name="un_avis_par_personne"),
    )
    op.create_index(
        op.f("ix_avis_equipe_commande_id"), "avis_equipe", ["commande_id"], unique=False
    )
    op.add_column("membres_equipe", sa.Column("poste_id", sa.Uuid(), nullable=True))
    op.create_index(
        op.f("ix_membres_equipe_poste_id"), "membres_equipe", ["poste_id"], unique=False
    )
    op.create_foreign_key(
        op.f("fk_membres_equipe_poste_id_postes_equipe"),
        "membres_equipe",
        "postes_equipe",
        ["poste_id"],
        ["id"],
    )


def downgrade() -> None:
    op.drop_constraint(
        op.f("fk_membres_equipe_poste_id_postes_equipe"), "membres_equipe", type_="foreignkey"
    )
    op.drop_index(op.f("ix_membres_equipe_poste_id"), table_name="membres_equipe")
    op.drop_column("membres_equipe", "poste_id")
    op.drop_index(op.f("ix_avis_equipe_commande_id"), table_name="avis_equipe")
    op.drop_table("avis_equipe")
    op.drop_table("postes_equipe")
