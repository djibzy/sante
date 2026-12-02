"""Pilotage : plan d'action, risques, indicateurs et leurs valeurs par semaine ; calendrier des
publications et pré-test d'un contenu ; préparation du lieu d'une activité ; analyse de départ et
évaluation finale d'une campagne.

Révision : 0005
Précédente : 0004
Créée le : 2026-12-01 22:08:13.191781
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "actions",
        sa.Column("campagne_id", sa.Uuid(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("titre", sa.String(length=200), nullable=False),
        sa.Column("phase", sa.String(length=16), nullable=False),
        sa.Column("responsable", sa.String(length=120), nullable=False),
        sa.Column("echeance", sa.Date(), nullable=True),
        sa.Column("statut", sa.String(length=10), nullable=False),
        sa.Column("depend_de", sa.Uuid(), nullable=True),
        sa.Column("preuve", sa.String(length=200), nullable=False),
        sa.Column("blocage", sa.String(length=200), nullable=False),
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
            "phase IN ('analyse', 'strategie', 'creation', 'mise_en_oeuvre', 'evaluation')",
            name=op.f("ck_actions_phase_valide"),
        ),
        sa.CheckConstraint(
            "statut IN ('a_faire', 'en_cours', 'faite', 'bloquee', 'abandonnee')",
            name=op.f("ck_actions_statut_valide"),
        ),
        sa.CheckConstraint(
            "depend_de IS NULL OR depend_de <> id", name=op.f("ck_actions_pas_d_elle_meme")
        ),
        sa.ForeignKeyConstraint(
            ["campagne_id"],
            ["campagnes.id"],
            name=op.f("fk_actions_campagne_id_campagnes"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["depend_de"],
            ["actions.id"],
            name=op.f("fk_actions_depend_de_actions"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_actions")),
    )
    op.create_index("ix_actions_campagne", "actions", ["campagne_id", "position"], unique=False)
    op.create_table(
        "indicateurs",
        sa.Column("campagne_id", sa.Uuid(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("code", sa.String(length=8), nullable=False),
        sa.Column("libelle", sa.String(length=200), nullable=False),
        sa.Column("definition", sa.String(length=200), nullable=False),
        sa.Column("source", sa.String(length=200), nullable=False),
        sa.Column("niveau", sa.String(length=14), nullable=False),
        sa.Column("calcul", sa.String(length=24), nullable=False),
        sa.Column("cumul", sa.String(length=8), nullable=False),
        sa.Column("personnes", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("cible", sa.BigInteger(), nullable=True),
        sa.Column(
            "partage_partenaire", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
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
            "calcul IN ('', 'contenus_publies', 'directs_tenus', 'seances_tenues', 'participations', 'benevoles_formes', 'missions_realisees', 'publications_declarees')",
            name=op.f("ck_indicateurs_calcul_valide"),
        ),
        sa.CheckConstraint(
            "cumul IN ('somme', 'dernier')", name=op.f("ck_indicateurs_cumul_valide")
        ),
        sa.CheckConstraint(
            "niveau IN ('moyens', 'activites', 'realisations', 'effets')",
            name=op.f("ck_indicateurs_niveau_valide"),
        ),
        sa.CheckConstraint(
            "cible IS NULL OR cible >= 0", name=op.f("ck_indicateurs_cible_positive")
        ),
        sa.ForeignKeyConstraint(
            ["campagne_id"],
            ["campagnes.id"],
            name=op.f("fk_indicateurs_campagne_id_campagnes"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_indicateurs")),
    )
    op.create_index(
        "ix_indicateurs_campagne", "indicateurs", ["campagne_id", "position"], unique=False
    )
    op.create_table(
        "risques",
        sa.Column("campagne_id", sa.Uuid(), nullable=False),
        sa.Column("titre", sa.String(length=200), nullable=False),
        sa.Column("probabilite", sa.String(length=8), nullable=False),
        sa.Column("gravite", sa.String(length=8), nullable=False),
        sa.Column("parade", sa.String(length=200), nullable=False),
        sa.Column("responsable", sa.String(length=120), nullable=False),
        sa.Column("statut", sa.String(length=10), nullable=False),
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
            "gravite IN ('faible', 'moyenne', 'forte')", name=op.f("ck_risques_gravite_valide")
        ),
        sa.CheckConstraint(
            "probabilite IN ('faible', 'moyenne', 'forte')",
            name=op.f("ck_risques_probabilite_valide"),
        ),
        sa.CheckConstraint(
            "statut IN ('ouvert', 'surveille', 'clos')", name=op.f("ck_risques_statut_valide")
        ),
        sa.ForeignKeyConstraint(
            ["campagne_id"],
            ["campagnes.id"],
            name=op.f("fk_risques_campagne_id_campagnes"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_risques")),
    )
    op.create_index("ix_risques_campagne", "risques", ["campagne_id"], unique=False)
    op.create_table(
        "valeurs_indicateurs",
        sa.Column("indicateur_id", sa.Uuid(), nullable=False),
        sa.Column("semaine", sa.SmallInteger(), nullable=False),
        sa.Column("valeur", sa.BigInteger(), nullable=True),
        sa.Column("petit", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("saisi_par", sa.Uuid(), nullable=True),
        sa.Column(
            "saisi_le", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "NOT (petit AND valeur IS NOT NULL)",
            name=op.f("ck_valeurs_indicateurs_valeur_coherente"),
        ),
        sa.CheckConstraint(
            "semaine BETWEEN 0 AND 104", name=op.f("ck_valeurs_indicateurs_semaine_valide")
        ),
        sa.CheckConstraint(
            "valeur IS NULL OR valeur >= 0", name=op.f("ck_valeurs_indicateurs_valeur_positive")
        ),
        sa.ForeignKeyConstraint(
            ["indicateur_id"],
            ["indicateurs.id"],
            name=op.f("fk_valeurs_indicateurs_indicateur_id_indicateurs"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_valeurs_indicateurs")),
        sa.UniqueConstraint("indicateur_id", "semaine", name="uq_valeurs_indicateurs_semaine"),
    )
    op.add_column(
        "activites",
        sa.Column(
            "autorisation", sa.String(length=12), server_default="sans_objet", nullable=False
        ),
    )
    op.add_column(
        "activites", sa.Column("materiel", sa.String(length=200), server_default="", nullable=False)
    )
    op.add_column(
        "activites", sa.Column("secours", sa.String(length=200), server_default="", nullable=False)
    )
    op.add_column(
        "campagnes", sa.Column("constat", sa.String(length=200), server_default="", nullable=False)
    )
    op.add_column(
        "campagnes",
        sa.Column("sources_constat", sa.String(length=200), server_default="", nullable=False),
    )
    op.add_column(
        "campagnes", sa.Column("lecons", sa.String(length=200), server_default="", nullable=False)
    )
    op.add_column(
        "campagnes", sa.Column("suites", sa.String(length=200), server_default="", nullable=False)
    )
    op.add_column("campagnes", sa.Column("evaluee_le", sa.DateTime(timezone=True), nullable=True))
    op.add_column("contenus", sa.Column("prevu_le", sa.Date(), nullable=True))
    op.add_column("contenus", sa.Column("publie_le", sa.Date(), nullable=True))
    op.add_column(
        "contenus", sa.Column("pretest", sa.String(length=200), server_default="", nullable=False)
    )
    # Ajouté à la relecture : Alembic ne détecte pas une contrainte de contrôle sur une table
    # qui existe déjà.
    op.create_check_constraint(
        op.f("ck_activites_autorisation_valide"),
        "activites",
        "autorisation IN ('sans_objet', 'a_demander', 'demandee', 'obtenue')",
    )
    # Un contenu déjà publié prend pour jour de diffusion celui de sa dernière modification :
    # le calendrier et les indicateurs le comptent dès maintenant.
    op.execute(
        "UPDATE contenus SET publie_le = (modifie_le AT TIME ZONE 'UTC')::date "
        "WHERE statut = 'publie' AND publie_le IS NULL"
    )


def downgrade() -> None:
    op.drop_constraint(op.f("ck_activites_autorisation_valide"), "activites", type_="check")
    op.drop_column("contenus", "pretest")
    op.drop_column("contenus", "publie_le")
    op.drop_column("contenus", "prevu_le")
    op.drop_column("campagnes", "evaluee_le")
    op.drop_column("campagnes", "suites")
    op.drop_column("campagnes", "lecons")
    op.drop_column("campagnes", "sources_constat")
    op.drop_column("campagnes", "constat")
    op.drop_column("activites", "secours")
    op.drop_column("activites", "materiel")
    op.drop_column("activites", "autorisation")
    op.drop_table("valeurs_indicateurs")
    op.drop_index("ix_risques_campagne", table_name="risques")
    op.drop_table("risques")
    op.drop_index("ix_indicateurs_campagne", table_name="indicateurs")
    op.drop_table("indicateurs")
    op.drop_index("ix_actions_campagne", table_name="actions")
    op.drop_table("actions")
