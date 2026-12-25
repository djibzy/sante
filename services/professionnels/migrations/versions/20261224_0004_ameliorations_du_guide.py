"""Améliorations du guide : nouveau diplôme, annonces gardées, inscrits, employeurs, discussions du
canal. Chaque message déjà écrit devient une discussion sans réponse.

Révision : 0004
Précédente : 0003
Créée le : 2026-12-24 22:22:38.162161
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

METIERS = (
    "'infirmier', 'sage_femme', 'medecin', 'pharmacien', 'technicien', 'aide_soignant', 'autre'"
)


def upgrade() -> None:
    op.create_table(
        "changements",
        sa.Column("profil_id", sa.Uuid(), nullable=False),
        sa.Column("nom", sa.String(length=120), nullable=False),
        sa.Column("metier", sa.String(length=20), nullable=False),
        sa.Column("specialite", sa.String(length=120), nullable=False),
        sa.Column("numero_ordre", sa.String(length=40), nullable=False),
        sa.Column("statut", sa.String(length=20), nullable=False),
        sa.Column("motif", sa.String(length=300), nullable=False),
        sa.Column("demande_le", sa.DateTime(timezone=True), nullable=False),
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
        sa.CheckConstraint(f"metier IN ({METIERS})", name=op.f("ck_changements_metier_valide")),
        sa.CheckConstraint(
            "statut IN ('en_attente', 'refuse')", name=op.f("ck_changements_statut_valide")
        ),
        sa.ForeignKeyConstraint(
            ["profil_id"],
            ["profils.id"],
            name=op.f("fk_changements_profil_id_profils"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_changements")),
        sa.UniqueConstraint("profil_id", name=op.f("uq_changements_profil_id")),
    )
    op.create_table(
        "favoris",
        sa.Column("profil_id", sa.Uuid(), nullable=False),
        sa.Column("annonce_id", sa.Uuid(), nullable=False),
        sa.Column(
            "cree_le", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.ForeignKeyConstraint(
            ["annonce_id"],
            ["annonces.id"],
            name=op.f("fk_favoris_annonce_id_annonces"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["profil_id"],
            ["profils.id"],
            name=op.f("fk_favoris_profil_id_profils"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("profil_id", "annonce_id", name=op.f("pk_favoris")),
    )
    op.create_index(op.f("ix_favoris_annonce_id"), "favoris", ["annonce_id"], unique=False)
    op.create_table(
        "inscrits",
        sa.Column("annonce_id", sa.Uuid(), nullable=False),
        sa.Column("nom", sa.String(length=120), nullable=False),
        sa.Column("telephone", sa.String(length=20), nullable=False),
        sa.Column("precision", sa.String(length=300), nullable=False),
        sa.Column("cree_le", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["annonce_id"],
            ["annonces.id"],
            name=op.f("fk_inscrits_annonce_id_annonces"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_inscrits")),
        sa.UniqueConstraint("annonce_id", "telephone", name="uq_inscrits_annonce"),
    )
    op.add_column(
        "annonces",
        sa.Column("inscription_ici", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )
    op.add_column("annonces", sa.Column("mise_en_avant_jusqu_au", sa.Date(), nullable=True))
    op.add_column("annonces", sa.Column("depose_par", sa.Uuid(), nullable=True))
    op.add_column(
        "annonces",
        sa.Column("depose_par_nom", sa.String(length=120), server_default="", nullable=False),
    )
    op.add_column(
        "annonces", sa.Column("rappel_envoye_le", sa.DateTime(timezone=True), nullable=True)
    )
    op.create_check_constraint(
        op.f("ck_annonces_mise_en_avant_formation"),
        "annonces",
        "mise_en_avant_jusqu_au IS NULL OR type = 'formation'",
    )
    op.create_index(op.f("ix_annonces_depose_par"), "annonces", ["depose_par"], unique=False)
    op.add_column(
        "messages", sa.Column("sujet", sa.String(length=120), server_default="", nullable=False)
    )
    op.add_column(
        "messages", sa.Column("salon", sa.String(length=20), server_default="", nullable=False)
    )
    op.add_column("messages", sa.Column("reponse_a", sa.Uuid(), nullable=True))
    op.add_column("messages", sa.Column("dernier_id", sa.Uuid(), nullable=True))
    op.execute("UPDATE messages SET dernier_id = id")
    op.alter_column("messages", "dernier_id", existing_type=sa.Uuid(), nullable=False)
    op.create_check_constraint(
        op.f("ck_messages_salon_valide"), "messages", f"salon IN ('', {METIERS})"
    )
    op.create_index(op.f("ix_messages_dernier_id"), "messages", ["dernier_id"], unique=False)
    op.create_index(op.f("ix_messages_reponse_a"), "messages", ["reponse_a"], unique=False)
    op.create_foreign_key(
        op.f("fk_messages_reponse_a_messages"),
        "messages",
        "messages",
        ["reponse_a"],
        ["id"],
        ondelete="SET NULL",
    )
    op.add_column("profils", sa.Column("disponible_le", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "profils",
        sa.Column("disponible_contact", sa.String(length=20), server_default="", nullable=False),
    )
    op.add_column(
        "reglages",
        sa.Column(
            "employeurs_ouverts", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
    )
    op.add_column(
        "reglages", sa.Column("regle_verification", sa.Text(), server_default="", nullable=False)
    )


def downgrade() -> None:
    op.drop_column("reglages", "regle_verification")
    op.drop_column("reglages", "employeurs_ouverts")
    op.drop_column("profils", "disponible_contact")
    op.drop_column("profils", "disponible_le")
    op.drop_constraint(op.f("fk_messages_reponse_a_messages"), "messages", type_="foreignkey")
    op.drop_index(op.f("ix_messages_reponse_a"), table_name="messages")
    op.drop_index(op.f("ix_messages_dernier_id"), table_name="messages")
    op.drop_constraint(op.f("ck_messages_salon_valide"), "messages", type_="check")
    op.drop_column("messages", "dernier_id")
    op.drop_column("messages", "reponse_a")
    op.drop_column("messages", "salon")
    op.drop_column("messages", "sujet")
    op.drop_constraint(op.f("ck_annonces_mise_en_avant_formation"), "annonces", type_="check")
    op.drop_index(op.f("ix_annonces_depose_par"), table_name="annonces")
    op.drop_column("annonces", "rappel_envoye_le")
    op.drop_column("annonces", "depose_par_nom")
    op.drop_column("annonces", "depose_par")
    op.drop_column("annonces", "mise_en_avant_jusqu_au")
    op.drop_column("annonces", "inscription_ici")
    op.drop_table("inscrits")
    op.drop_index(op.f("ix_favoris_annonce_id"), table_name="favoris")
    op.drop_table("favoris")
    op.drop_table("changements")
