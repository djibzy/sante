"""Factures et paiements, suspensions datées, prorata du forfait, pièces manquantes réglées,
signatures, saisies sans réseau, jours fériés, réglages, équipe et projets du studio.

Un contrat déjà suspendu l'est depuis sa dernière modification ; un passage oublié ne se cherche
pas avant la dernière modification du contrat.

Révision : 0005
Précédente : 0004
Créée le : 2026-12-24
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "compteurs_factures",
        sa.Column("annee", sa.Integer(), autoincrement=False, nullable=False),
        sa.Column("dernier", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("annee", name=op.f("pk_compteurs_factures")),
    )
    op.create_table(
        "jours_feries",
        sa.Column("jour", sa.Date(), nullable=False),
        sa.Column("nom", sa.String(length=80), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_jours_feries")),
        sa.UniqueConstraint("jour", name=op.f("uq_jours_feries_jour")),
    )
    op.create_table(
        "membres_equipe",
        sa.Column("compte_id", sa.Uuid(), nullable=False),
        sa.Column("nom", sa.String(length=120), nullable=False),
        sa.Column("telephone", sa.String(length=20), nullable=False),
        sa.Column("role", sa.String(length=40), nullable=False),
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
            "role IN ('prestations:admin', 'prestations:terrain')",
            name=op.f("ck_membres_equipe_role_valide"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_membres_equipe")),
        sa.UniqueConstraint("compte_id", "role", name=op.f("uq_membres_equipe_compte_id")),
    )
    op.create_table(
        "reglages",
        sa.Column("id", sa.SmallInteger(), autoincrement=False, nullable=False),
        sa.Column("coordonnees", sa.Text(), nullable=False),
        sa.Column("mentions_legales", sa.Text(), nullable=False),
        sa.Column("delai_paiement_jours", sa.Integer(), nullable=False),
        sa.Column("cout_passage", sa.Integer(), nullable=True),
        sa.Column("regle_pieces_perdues", sa.Text(), nullable=False),
        sa.Column("delai_piece_perdue_jours", sa.Integer(), nullable=True),
        sa.Column("second_code_exige", sa.Boolean(), nullable=False),
        sa.CheckConstraint(
            "cout_passage IS NULL OR cout_passage >= 0",
            name=op.f("ck_reglages_cout_passage_positif"),
        ),
        sa.CheckConstraint(
            "delai_paiement_jours BETWEEN 0 AND 180", name=op.f("ck_reglages_delai_paiement_valide")
        ),
        sa.CheckConstraint(
            "delai_piece_perdue_jours IS NULL OR delai_piece_perdue_jours BETWEEN 1 AND 180",
            name=op.f("ck_reglages_delai_piece_perdue_valide"),
        ),
        sa.CheckConstraint("id = 1", name=op.f("ck_reglages_ligne_unique")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_reglages")),
    )
    op.create_table(
        "factures",
        sa.Column("contrat_id", sa.Uuid(), nullable=False),
        sa.Column("mois", sa.String(length=7), nullable=False),
        sa.Column("annee", sa.Integer(), nullable=False),
        sa.Column("numero", sa.Integer(), nullable=False),
        sa.Column("montant", sa.Integer(), nullable=False),
        sa.Column("releve", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("coordonnees", sa.Text(), nullable=False),
        sa.Column("mentions_legales", sa.Text(), nullable=False),
        sa.Column("emise_le", sa.DateTime(timezone=True), nullable=False),
        sa.Column("emise_par", sa.Uuid(), nullable=True),
        sa.Column("echeance_le", sa.Date(), nullable=False),
        sa.Column("envoyee_le", sa.DateTime(timezone=True), nullable=True),
        sa.Column("empreinte_cle", sa.String(length=64), nullable=True),
        sa.Column("annulee_le", sa.DateTime(timezone=True), nullable=True),
        sa.Column("motif_annulation", sa.String(length=200), server_default="", nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint("montant > 0", name=op.f("ck_factures_montant_positif")),
        sa.ForeignKeyConstraint(
            ["contrat_id"], ["contrats.id"], name=op.f("fk_factures_contrat_id_contrats")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_factures")),
        sa.UniqueConstraint("annee", "numero", name=op.f("uq_factures_annee")),
        sa.UniqueConstraint("empreinte_cle", name=op.f("uq_factures_empreinte_cle")),
    )
    op.create_index(op.f("ix_factures_mois"), "factures", ["mois"], unique=False)
    op.create_index(
        "uq_factures_contrat_mois",
        "factures",
        ["contrat_id", "mois"],
        unique=True,
        postgresql_where=sa.text("annulee_le IS NULL"),
    )
    op.create_table(
        "suspensions",
        sa.Column("contrat_id", sa.Uuid(), nullable=False),
        sa.Column("debut_le", sa.Date(), nullable=False),
        sa.Column("fin_le", sa.Date(), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "fin_le IS NULL OR fin_le >= debut_le", name=op.f("ck_suspensions_dates_coherentes")
        ),
        sa.ForeignKeyConstraint(
            ["contrat_id"],
            ["contrats.id"],
            name=op.f("fk_suspensions_contrat_id_contrats"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_suspensions")),
    )
    op.create_index(op.f("ix_suspensions_contrat_id"), "suspensions", ["contrat_id"], unique=False)
    op.create_index(
        "uq_suspensions_en_cours",
        "suspensions",
        ["contrat_id"],
        unique=True,
        postgresql_where=sa.text("fin_le IS NULL"),
    )
    op.create_table(
        "paiements",
        sa.Column("facture_id", sa.Uuid(), nullable=False),
        sa.Column("montant", sa.Integer(), nullable=False),
        sa.Column("moyen", sa.String(length=15), nullable=False),
        sa.Column("recu_le", sa.Date(), nullable=False),
        sa.Column("reference", sa.String(length=80), server_default="", nullable=False),
        sa.Column("note_par", sa.Uuid(), nullable=True),
        sa.Column("cree_le", sa.DateTime(timezone=True), nullable=False),
        sa.Column("annule_le", sa.DateTime(timezone=True), nullable=True),
        sa.Column("motif_annulation", sa.String(length=200), server_default="", nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "moyen IN ('especes', 'orange_money', 'moov_money', 'virement', 'cheque')",
            name=op.f("ck_paiements_moyen_valide"),
        ),
        sa.CheckConstraint("montant > 0", name=op.f("ck_paiements_montant_positif")),
        sa.ForeignKeyConstraint(
            ["facture_id"], ["factures.id"], name=op.f("fk_paiements_facture_id_factures")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_paiements")),
    )
    op.create_index(op.f("ix_paiements_facture_id"), "paiements", ["facture_id"], unique=False)
    op.create_table(
        "projets_studio",
        sa.Column("numero", sa.Integer(), sa.Identity(always=False, start=101), nullable=False),
        sa.Column("demande_id", sa.Uuid(), nullable=True),
        sa.Column("service", sa.String(length=30), nullable=False),
        sa.Column("statut", sa.String(length=12), nullable=False),
        sa.Column("structure", sa.String(length=160), nullable=False),
        sa.Column("contact", sa.String(length=120), nullable=False),
        sa.Column("telephone", sa.String(length=20), nullable=False),
        sa.Column("forme", sa.String(length=10), nullable=False),
        sa.Column("offre", sa.Text(), nullable=False),
        sa.Column("montant", sa.Integer(), nullable=False),
        sa.Column("empreinte_cle", sa.String(length=64), nullable=True),
        sa.Column("envoyee_le", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reponse_le", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reponse_par", sa.String(length=120), server_default="", nullable=False),
        sa.Column("remarque", sa.Text(), server_default="", nullable=False),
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
            "forme IN ('mensuel', 'projet')", name=op.f("ck_projets_studio_forme_valide")
        ),
        sa.CheckConstraint(
            "statut IN ('brouillon', 'envoyee', 'acceptee', 'refusee', 'termine')",
            name=op.f("ck_projets_studio_statut_valide"),
        ),
        sa.CheckConstraint("montant >= 0", name=op.f("ck_projets_studio_montant_positif")),
        sa.ForeignKeyConstraint(
            ["demande_id"],
            ["demandes.id"],
            name=op.f("fk_projets_studio_demande_id_demandes"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_projets_studio")),
        sa.UniqueConstraint("demande_id", name=op.f("uq_projets_studio_demande_id")),
        sa.UniqueConstraint("empreinte_cle", name=op.f("uq_projets_studio_empreinte_cle")),
        sa.UniqueConstraint("numero", name=op.f("uq_projets_studio_numero")),
    )
    op.create_index(op.f("ix_projets_studio_statut"), "projets_studio", ["statut"], unique=False)
    op.create_table(
        "signatures",
        sa.Column("collecte_id", sa.Uuid(), nullable=False),
        sa.Column("moment", sa.String(length=10), nullable=False),
        sa.Column("image", sa.LargeBinary(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "moment IN ('enlevement', 'retour')", name=op.f("ck_signatures_moment_valide")
        ),
        sa.ForeignKeyConstraint(
            ["collecte_id"],
            ["collectes.id"],
            name=op.f("fk_signatures_collecte_id_collectes"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_signatures")),
        sa.UniqueConstraint("collecte_id", "moment", name=op.f("uq_signatures_collecte_id")),
    )
    op.create_table(
        "bilans_studio",
        sa.Column("projet_id", sa.Uuid(), nullable=False),
        sa.Column("mois", sa.String(length=7), nullable=False),
        sa.Column("abonnes", sa.Integer(), nullable=True),
        sa.Column("messages_recus", sa.Integer(), nullable=True),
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
            "coalesce(abonnes, 0) >= 0 AND coalesce(messages_recus, 0) >= 0",
            name=op.f("ck_bilans_studio_comptes_positifs"),
        ),
        sa.ForeignKeyConstraint(
            ["projet_id"],
            ["projets_studio.id"],
            name=op.f("fk_bilans_studio_projet_id_projets_studio"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_bilans_studio")),
        sa.UniqueConstraint("projet_id", "mois", name=op.f("uq_bilans_studio_projet_id")),
    )
    op.create_table(
        "publications_studio",
        sa.Column("projet_id", sa.Uuid(), nullable=False),
        sa.Column("prevue_le", sa.Date(), nullable=False),
        sa.Column("canal", sa.String(length=12), nullable=False),
        sa.Column("texte", sa.Text(), nullable=False),
        sa.Column("lien_visuel", sa.String(length=500), server_default="", nullable=False),
        sa.Column("statut", sa.String(length=10), nullable=False),
        sa.Column("remarque", sa.Text(), server_default="", nullable=False),
        sa.Column("decidee_le", sa.DateTime(timezone=True), nullable=True),
        sa.Column("decidee_par", sa.String(length=120), server_default="", nullable=False),
        sa.Column("publiee_le", sa.Date(), nullable=True),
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
            "canal IN ('facebook', 'whatsapp', 'instagram', 'tiktok', 'site', 'cartes')",
            name=op.f("ck_publications_studio_canal_valide"),
        ),
        sa.CheckConstraint(
            "statut IN ('proposee', 'a_revoir', 'validee', 'publiee')",
            name=op.f("ck_publications_studio_statut_valide"),
        ),
        sa.ForeignKeyConstraint(
            ["projet_id"],
            ["projets_studio.id"],
            name=op.f("fk_publications_studio_projet_id_projets_studio"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_publications_studio")),
    )
    op.create_index(
        op.f("ix_publications_studio_projet_id"), "publications_studio", ["projet_id"], unique=False
    )
    op.create_table(
        "reglements_manquants",
        sa.Column("ligne_id", sa.Uuid(), nullable=False),
        sa.Column("issue", sa.String(length=12), nullable=False),
        sa.Column("quantite", sa.Integer(), nullable=False),
        sa.Column("montant", sa.Integer(), nullable=True),
        sa.Column("note", sa.String(length=200), server_default="", nullable=False),
        sa.Column("regle_par", sa.Uuid(), nullable=True),
        sa.Column("cree_le", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "issue IN ('retrouvee', 'remplacee', 'remboursee')",
            name=op.f("ck_reglements_manquants_issue_valide"),
        ),
        sa.CheckConstraint(
            "montant IS NULL OR montant >= 0", name=op.f("ck_reglements_manquants_montant_positif")
        ),
        sa.CheckConstraint("quantite > 0", name=op.f("ck_reglements_manquants_quantite_positive")),
        sa.ForeignKeyConstraint(
            ["ligne_id"],
            ["lignes_collecte.id"],
            name=op.f("fk_reglements_manquants_ligne_id_lignes_collecte"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_reglements_manquants")),
    )
    op.create_index(
        op.f("ix_reglements_manquants_ligne_id"), "reglements_manquants", ["ligne_id"], unique=False
    )
    op.add_column("collectes", sa.Column("cle_enlevement", sa.Uuid(), nullable=True))
    op.add_column("collectes", sa.Column("cle_depot", sa.Uuid(), nullable=True))
    op.add_column("collectes", sa.Column("cle_retour", sa.Uuid(), nullable=True))
    op.add_column(
        "contrats",
        sa.Column(
            "forfait_au_prorata", sa.Boolean(), server_default=sa.text("true"), nullable=False
        ),
    )
    op.add_column("contrats", sa.Column("cout_passage", sa.Integer(), nullable=True))
    op.add_column("contrats", sa.Column("calendrier_depuis", sa.Date(), nullable=True))
    op.add_column("contrats", sa.Column("ordre_tournee", sa.Integer(), nullable=True))
    op.add_column(
        "contrats",
        sa.Column("position_carte", sa.String(length=300), server_default="", nullable=False),
    )
    op.add_column("partenaires", sa.Column("empreinte_cle", sa.String(length=64), nullable=True))
    op.create_check_constraint(
        op.f("ck_contrats_cout_passage_positif"),
        "contrats",
        "cout_passage IS NULL OR cout_passage >= 0",
    )
    op.execute(
        "UPDATE contrats SET calendrier_depuis = "
        "greatest(debut_le, (modifie_le AT TIME ZONE 'UTC')::date)"
    )
    op.execute(
        "INSERT INTO suspensions (id, contrat_id, debut_le) "
        "SELECT gen_random_uuid(), id, (modifie_le AT TIME ZONE 'UTC')::date "
        "FROM contrats WHERE statut = 'suspendu'"
    )
    op.create_unique_constraint(
        op.f("uq_partenaires_empreinte_cle"), "partenaires", ["empreinte_cle"]
    )


def downgrade() -> None:
    op.drop_constraint(op.f("uq_partenaires_empreinte_cle"), "partenaires", type_="unique")
    op.drop_column("partenaires", "empreinte_cle")
    op.drop_column("contrats", "position_carte")
    op.drop_column("contrats", "ordre_tournee")
    op.drop_column("contrats", "calendrier_depuis")
    op.drop_constraint(op.f("ck_contrats_cout_passage_positif"), "contrats", type_="check")
    op.drop_column("contrats", "cout_passage")
    op.drop_column("contrats", "forfait_au_prorata")
    op.drop_column("collectes", "cle_retour")
    op.drop_column("collectes", "cle_depot")
    op.drop_column("collectes", "cle_enlevement")
    op.drop_index(op.f("ix_reglements_manquants_ligne_id"), table_name="reglements_manquants")
    op.drop_table("reglements_manquants")
    op.drop_index(op.f("ix_publications_studio_projet_id"), table_name="publications_studio")
    op.drop_table("publications_studio")
    op.drop_table("bilans_studio")
    op.drop_table("signatures")
    op.drop_index(op.f("ix_projets_studio_statut"), table_name="projets_studio")
    op.drop_table("projets_studio")
    op.drop_index(op.f("ix_paiements_facture_id"), table_name="paiements")
    op.drop_table("paiements")
    op.drop_index(
        "uq_suspensions_en_cours",
        table_name="suspensions",
        postgresql_where=sa.text("fin_le IS NULL"),
    )
    op.drop_index(op.f("ix_suspensions_contrat_id"), table_name="suspensions")
    op.drop_table("suspensions")
    op.drop_index(
        "uq_factures_contrat_mois",
        table_name="factures",
        postgresql_where=sa.text("annulee_le IS NULL"),
    )
    op.drop_index(op.f("ix_factures_mois"), table_name="factures")
    op.drop_table("factures")
    op.drop_table("reglages")
    op.drop_table("membres_equipe")
    op.drop_table("jours_feries")
    op.drop_table("compteurs_factures")
