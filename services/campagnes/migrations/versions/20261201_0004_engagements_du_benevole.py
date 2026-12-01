"""Engagements du bénévole : une activité dit sa nature (terrain, formation, direct) ; un
bénévole signale un problème au pilotage ; il donne son avis en fin de campagne, gardé en totaux
seulement.

Révision : 0004
Précédente : 0003
Créée le : 2026-12-01 21:35:54.936149
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "avis_donnes",
        sa.Column("campagne_id", sa.Uuid(), nullable=False),
        sa.Column("compte_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["campagne_id"],
            ["campagnes.id"],
            name=op.f("fk_avis_donnes_campagne_id_campagnes"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_avis_donnes")),
        sa.UniqueConstraint("campagne_id", "compte_id", name="uq_avis_donnes_compte"),
    )
    op.create_table(
        "avis_totaux",
        sa.Column("campagne_id", sa.Uuid(), nullable=False),
        sa.Column("question", sa.String(length=12), nullable=False),
        sa.Column("note", sa.SmallInteger(), nullable=False),
        sa.Column("nombre", sa.Integer(), nullable=False),
        sa.CheckConstraint("nombre >= 0", name=op.f("ck_avis_totaux_nombre_positif")),
        sa.CheckConstraint("note BETWEEN 1 AND 4", name=op.f("ck_avis_totaux_note_valide")),
        sa.ForeignKeyConstraint(
            ["campagne_id"],
            ["campagnes.id"],
            name=op.f("fk_avis_totaux_campagne_id_campagnes"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("campagne_id", "question", "note", name=op.f("pk_avis_totaux")),
    )
    op.create_table(
        "signalements",
        sa.Column("campagne_id", sa.Uuid(), nullable=False),
        sa.Column("profil_id", sa.Uuid(), nullable=True),
        sa.Column("auteur_compte", sa.Uuid(), nullable=True),
        sa.Column("activite_id", sa.Uuid(), nullable=True),
        sa.Column("nature", sa.String(length=14), nullable=False),
        sa.Column("message", sa.String(length=200), nullable=False),
        sa.Column("statut", sa.String(length=10), nullable=False),
        sa.Column("reponse", sa.String(length=200), nullable=False),
        sa.Column("traite_par", sa.Uuid(), nullable=True),
        sa.Column("traite_le", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revision", sa.Integer(), nullable=False),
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
            "nature IN ('securite', 'comportement', 'materiel', 'organisation', 'autre')",
            name=op.f("ck_signalements_nature_valide"),
        ),
        sa.CheckConstraint(
            "statut IN ('ouvert', 'en_cours', 'clos')", name=op.f("ck_signalements_statut_valide")
        ),
        sa.ForeignKeyConstraint(
            ["activite_id"],
            ["activites.id"],
            name=op.f("fk_signalements_activite_id_activites"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["campagne_id"],
            ["campagnes.id"],
            name=op.f("fk_signalements_campagne_id_campagnes"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["profil_id"],
            ["profils.id"],
            name=op.f("fk_signalements_profil_id_profils"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_signalements")),
    )
    op.create_index("ix_signalements_auteur", "signalements", ["auteur_compte"], unique=False)
    op.create_index(
        "ix_signalements_campagne", "signalements", ["campagne_id", "statut"], unique=False
    )
    op.add_column(
        "activites",
        sa.Column("nature", sa.String(length=10), server_default="terrain", nullable=False),
    )
    # Ajouté à la relecture : Alembic ne détecte pas une contrainte de contrôle sur une table
    # qui existe déjà.
    op.create_check_constraint(
        op.f("ck_activites_nature_valide"),
        "activites",
        "nature IN ('terrain', 'formation', 'direct')",
    )


def downgrade() -> None:
    op.drop_constraint(op.f("ck_activites_nature_valide"), "activites", type_="check")
    op.drop_column("activites", "nature")
    op.drop_index("ix_signalements_campagne", table_name="signalements")
    op.drop_index("ix_signalements_auteur", table_name="signalements")
    op.drop_table("signalements")
    op.drop_table("avis_totaux")
    op.drop_table("avis_donnes")
