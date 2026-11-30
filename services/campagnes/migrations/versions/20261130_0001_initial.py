"""Campagnes : habilitations, campagnes, activités, contenus, annuaire, missions, digital.

Générée par Alembic puis relue : les comptages gardent leur contrainte « jamais de 0 à 4 »,
les unicités (un plan par jour, une offre par réseau et format, une publication comptée une
fois, une fiche de bénévole liée à un seul compte actif) sont dans la base.

Révision : 0001
Précédente :
Créée le : 2026-11-30 01:18:28.363703
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "compteurs",
        sa.Column("cle", sa.String(length=40), nullable=False),
        sa.Column("valeur", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("cle", name=op.f("pk_compteurs")),
    )
    op.create_table(
        "journal_audit",
        sa.Column("acteur_id", sa.Uuid(), nullable=True),
        sa.Column("action", sa.String(length=80), nullable=False),
        sa.Column("objet_type", sa.String(length=80), nullable=True),
        sa.Column("objet_id", sa.String(length=64), nullable=True),
        sa.Column("details", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("adresse_ip", sa.String(length=45), nullable=True),
        sa.Column(
            "cree_le", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_journal_audit")),
    )
    op.create_index(
        op.f("ix_journal_audit_acteur_id"), "journal_audit", ["acteur_id"], unique=False
    )
    op.create_table(
        "profils",
        sa.Column("prenom", sa.String(length=80), nullable=False),
        sa.Column("nom", sa.String(length=80), nullable=False),
        sa.Column("telephone", sa.String(length=20), nullable=False),
        sa.Column("zone", sa.String(length=100), nullable=False),
        sa.Column("equipe", sa.String(length=100), nullable=False),
        sa.Column("disponibilites", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("role", sa.String(length=80), nullable=False),
        sa.Column("statut_demande", sa.String(length=12), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("cree_par", sa.Uuid(), nullable=True),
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
            "statut_demande IN ('en_attente', 'approuvee', 'refusee')",
            name=op.f("ck_profils_statut"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_profils")),
    )
    op.create_table(
        "reglages",
        sa.Column("cle", sa.String(length=40), nullable=False),
        sa.Column("valeur", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "modifie_le",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("cle", name=op.f("pk_reglages")),
    )
    op.create_table(
        "structures",
        sa.Column("nom", sa.String(length=200), nullable=False),
        sa.Column("type", sa.String(length=80), nullable=False),
        sa.Column("region", sa.String(length=100), nullable=False),
        sa.Column("commune", sa.String(length=100), nullable=False),
        sa.Column("contact_nom", sa.String(length=120), nullable=False),
        sa.Column("contact_canal", sa.String(length=200), nullable=False),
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
        sa.PrimaryKeyConstraint("id", name=op.f("pk_structures")),
    )
    op.create_table(
        "campagnes",
        sa.Column("numero", sa.Integer(), sa.Identity(always=False, start=101), nullable=False),
        sa.Column("nom", sa.String(length=200), nullable=False),
        sa.Column("theme", sa.String(length=200), nullable=False),
        sa.Column("mode", sa.String(length=10), nullable=False),
        sa.Column("structure_id", sa.Uuid(), nullable=True),
        sa.Column("region", sa.String(length=100), nullable=False),
        sa.Column("commune", sa.String(length=100), nullable=False),
        sa.Column("lieux", sa.String(length=200), nullable=False),
        sa.Column("public", sa.String(length=200), nullable=False),
        sa.Column("taille_audience", sa.Integer(), nullable=True),
        sa.Column("langues", sa.String(length=200), nullable=False),
        sa.Column("debut_le", sa.Date(), nullable=True),
        sa.Column("fin_le", sa.Date(), nullable=True),
        sa.Column("objectif", sa.String(length=200), nullable=False),
        sa.Column("changement", sa.String(length=200), nullable=False),
        sa.Column("canaux", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("cycle", sa.String(length=10), nullable=False),
        sa.Column(
            "relecture_clinique_requise",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column(
            "validation_medicale", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        sa.Column(
            "validation_direction", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        sa.Column(
            "validation_structure", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        sa.Column("relecteur_clinique", sa.String(length=120), nullable=False),
        sa.Column("reference_validations", sa.String(length=200), nullable=False),
        sa.Column(
            "portail_partenaire", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        sa.Column("objectif_partenaire", sa.String(length=200), nullable=False),
        sa.Column("conservation_jusqu_au", sa.Date(), nullable=True),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("cree_par", sa.Uuid(), nullable=True),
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
            "cycle IN ('brouillon', 'pret', 'en_cours', 'cloturee', 'archivee')",
            name=op.f("ck_campagnes_cycle_valide"),
        ),
        sa.CheckConstraint(
            "mode IN ('physique', 'digitale', 'mixte')", name=op.f("ck_campagnes_mode_valide")
        ),
        sa.CheckConstraint(
            "fin_le IS NULL OR debut_le IS NULL OR fin_le >= debut_le",
            name=op.f("ck_campagnes_dates"),
        ),
        sa.ForeignKeyConstraint(
            ["structure_id"],
            ["structures.id"],
            name=op.f("fk_campagnes_structure_id_structures"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_campagnes")),
        sa.UniqueConstraint("numero", name=op.f("uq_campagnes_numero")),
    )
    op.create_table(
        "membres",
        sa.Column("compte_id", sa.Uuid(), nullable=False),
        sa.Column("nom", sa.String(length=120), nullable=False),
        sa.Column("role", sa.String(length=24), nullable=False),
        sa.Column(
            "toutes_campagnes", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        sa.Column("structure_id", sa.Uuid(), nullable=True),
        sa.Column("profil_id", sa.Uuid(), nullable=True),
        sa.Column("statut", sa.String(length=8), nullable=False),
        sa.Column("expire_le", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cree_par", sa.Uuid(), nullable=True),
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
            "role IN ('direction', 'responsable_benevoles', 'benevole', 'partenaire')",
            name=op.f("ck_membres_role_local"),
        ),
        sa.CheckConstraint("statut IN ('actif', 'retire')", name=op.f("ck_membres_statut_valide")),
        sa.ForeignKeyConstraint(
            ["profil_id"],
            ["profils.id"],
            name=op.f("fk_membres_profil_id_profils"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["structure_id"],
            ["structures.id"],
            name=op.f("fk_membres_structure_id_structures"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_membres")),
        sa.UniqueConstraint("compte_id", name=op.f("uq_membres_compte_id")),
    )
    op.create_index(
        "uq_membres_profil_actif",
        "membres",
        ["profil_id"],
        unique=True,
        postgresql_where=sa.text("profil_id IS NOT NULL AND statut = 'actif'"),
    )
    op.create_table(
        "activites",
        sa.Column("campagne_id", sa.Uuid(), nullable=False),
        sa.Column("titre", sa.String(length=200), nullable=False),
        sa.Column("jour", sa.Date(), nullable=True),
        sa.Column("heure_debut", sa.Time(), nullable=True),
        sa.Column("heure_fin", sa.Time(), nullable=True),
        sa.Column("lieu", sa.String(length=200), nullable=False),
        sa.Column("responsable", sa.String(length=120), nullable=False),
        sa.Column("prevu", sa.Integer(), nullable=True),
        sa.Column("observe", sa.Integer(), nullable=True),
        sa.Column("observe_petit", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("preuve", sa.String(length=200), nullable=False),
        sa.Column("statut", sa.String(length=12), nullable=False),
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
            "statut IN ('a_preparer', 'confirmee', 'realisee', 'reportee', 'annulee')",
            name=op.f("ck_activites_statut_valide"),
        ),
        sa.CheckConstraint(
            "NOT (observe_petit AND observe IS NOT NULL)",
            name=op.f("ck_activites_observe_coherent"),
        ),
        sa.CheckConstraint(
            "observe IS NULL OR observe >= 5", name=op.f("ck_activites_pas_de_petit_nombre")
        ),
        sa.ForeignKeyConstraint(
            ["campagne_id"],
            ["campagnes.id"],
            name=op.f("fk_activites_campagne_id_campagnes"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_activites")),
    )
    op.create_index("ix_activites_campagne", "activites", ["campagne_id", "jour"], unique=False)
    op.create_table(
        "contenus",
        sa.Column("campagne_id", sa.Uuid(), nullable=False),
        sa.Column("titre", sa.String(length=200), nullable=False),
        sa.Column("format", sa.String(length=40), nullable=False),
        sa.Column("canal", sa.String(length=100), nullable=False),
        sa.Column("statut", sa.String(length=10), nullable=False),
        sa.Column("texte_publication", sa.String(length=200), nullable=False),
        sa.Column("lien", sa.String(length=1500), nullable=False),
        sa.Column(
            "valide_direction", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        sa.Column("valide_medical", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("relecteur", sa.String(length=120), nullable=False),
        sa.Column("reference", sa.String(length=200), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("version_approuvee", sa.Integer(), nullable=True),
        sa.Column("approuve_le", sa.DateTime(timezone=True), nullable=True),
        sa.Column("approuve_par", sa.Uuid(), nullable=True),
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
            "statut IN ('idee', 'script', 'a_valider', 'pret', 'publie')",
            name=op.f("ck_contenus_statut_valide"),
        ),
        sa.ForeignKeyConstraint(
            ["campagne_id"],
            ["campagnes.id"],
            name=op.f("fk_contenus_campagne_id_campagnes"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_contenus")),
    )
    op.create_index("ix_contenus_campagne", "contenus", ["campagne_id"], unique=False)
    op.create_table(
        "demandes_acces",
        sa.Column("compte_id", sa.Uuid(), nullable=False),
        sa.Column("nom", sa.String(length=120), nullable=False),
        sa.Column("type", sa.String(length=12), nullable=False),
        sa.Column("localite", sa.String(length=100), nullable=False),
        sa.Column("statut", sa.String(length=12), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("tentative", sa.SmallInteger(), nullable=False),
        sa.Column("notice_version", sa.String(length=40), nullable=False),
        sa.Column("notice_empreinte", sa.String(length=64), nullable=False),
        sa.Column("consenti_le", sa.DateTime(timezone=True), nullable=False),
        sa.Column("decide_par", sa.Uuid(), nullable=True),
        sa.Column("decide_le", sa.DateTime(timezone=True), nullable=True),
        sa.Column("note_decision", sa.String(length=200), nullable=False),
        sa.Column("membre_id", sa.Uuid(), nullable=True),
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
            "statut IN ('en_attente', 'approuvee', 'refusee')",
            name=op.f("ck_demandes_acces_statut_valide"),
        ),
        sa.CheckConstraint(
            "type IN ('equipe', 'benevole', 'partenaire')",
            name=op.f("ck_demandes_acces_type_valide"),
        ),
        sa.ForeignKeyConstraint(
            ["membre_id"],
            ["membres.id"],
            name=op.f("fk_demandes_acces_membre_id_membres"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_demandes_acces")),
        sa.UniqueConstraint("compte_id", name=op.f("uq_demandes_acces_compte_id")),
    )
    op.create_index(
        "ix_demandes_acces_statut", "demandes_acces", ["statut", "modifie_le"], unique=False
    )
    op.create_table(
        "membres_campagnes",
        sa.Column("membre_id", sa.Uuid(), nullable=False),
        sa.Column("campagne_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["campagne_id"],
            ["campagnes.id"],
            name=op.f("fk_membres_campagnes_campagne_id_campagnes"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["membre_id"],
            ["membres.id"],
            name=op.f("fk_membres_campagnes_membre_id_membres"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("membre_id", "campagne_id", name=op.f("pk_membres_campagnes")),
    )
    op.create_table(
        "objectifs_digitaux",
        sa.Column("campagne_id", sa.Uuid(), nullable=False),
        sa.Column("reseau", sa.String(length=20), nullable=False),
        sa.Column("format", sa.String(length=20), nullable=False),
        sa.Column("mesure", sa.String(length=20), nullable=False),
        sa.Column("cible", sa.BigInteger(), nullable=True),
        sa.Column("source", sa.String(length=10), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "source IN ('hypothese', 'approuve')", name=op.f("ck_objectifs_digitaux_source_valide")
        ),
        sa.CheckConstraint(
            "cible IS NULL OR cible >= 0", name=op.f("ck_objectifs_digitaux_cible_positive")
        ),
        sa.ForeignKeyConstraint(
            ["campagne_id"],
            ["campagnes.id"],
            name=op.f("fk_objectifs_digitaux_campagne_id_campagnes"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_objectifs_digitaux")),
        sa.UniqueConstraint(
            "campagne_id", "reseau", "format", "mesure", name="uq_objectifs_digitaux"
        ),
    )
    op.create_table(
        "plans_digitaux",
        sa.Column("campagne_id", sa.Uuid(), nullable=False),
        sa.Column("jour", sa.Date(), nullable=False),
        sa.Column("mode_choix", sa.String(length=8), nullable=False),
        sa.Column("max_choix", sa.SmallInteger(), nullable=False),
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
            "mode_choix IN ('unique', 'multiple')", name=op.f("ck_plans_digitaux_mode_valide")
        ),
        sa.CheckConstraint(
            "statut IN ('brouillon', 'publie', 'ferme')",
            name=op.f("ck_plans_digitaux_statut_valide"),
        ),
        sa.CheckConstraint("max_choix BETWEEN 1 AND 7", name=op.f("ck_plans_digitaux_max_choix")),
        sa.ForeignKeyConstraint(
            ["campagne_id"],
            ["campagnes.id"],
            name=op.f("fk_plans_digitaux_campagne_id_campagnes"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_plans_digitaux")),
        sa.UniqueConstraint("campagne_id", "jour", name="uq_plans_digitaux_jour"),
    )
    op.create_table(
        "offres_digitales",
        sa.Column("plan_id", sa.Uuid(), nullable=False),
        sa.Column("position", sa.SmallInteger(), nullable=False),
        sa.Column("titre", sa.String(length=200), nullable=False),
        sa.Column("reseau", sa.String(length=20), nullable=False),
        sa.Column("format", sa.String(length=20), nullable=False),
        sa.Column("consignes", sa.String(length=200), nullable=False),
        sa.Column("contenu_id", sa.Uuid(), nullable=False),
        sa.Column("contenu_version", sa.Integer(), nullable=False),
        sa.Column("lien_ressource", sa.String(length=1500), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["contenu_id"],
            ["contenus.id"],
            name=op.f("fk_offres_digitales_contenu_id_contenus"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["plan_id"],
            ["plans_digitaux.id"],
            name=op.f("fk_offres_digitales_plan_id_plans_digitaux"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_offres_digitales")),
        sa.UniqueConstraint(
            "plan_id", "reseau", "format", name="uq_offres_digitales_reseau_format"
        ),
    )
    op.create_table(
        "affectations",
        sa.Column("campagne_id", sa.Uuid(), nullable=False),
        sa.Column("profil_id", sa.Uuid(), nullable=False),
        sa.Column("genre", sa.String(length=8), nullable=False),
        sa.Column("activite_id", sa.Uuid(), nullable=True),
        sa.Column("plan_id", sa.Uuid(), nullable=True),
        sa.Column("offre_id", sa.Uuid(), nullable=True),
        sa.Column("titre", sa.String(length=200), nullable=False),
        sa.Column("jour", sa.Date(), nullable=True),
        sa.Column("heure_debut", sa.Time(), nullable=True),
        sa.Column("heure_fin", sa.Time(), nullable=True),
        sa.Column("referent", sa.String(length=120), nullable=False),
        sa.Column("statut", sa.String(length=10), nullable=False),
        sa.Column("presence", sa.String(length=12), nullable=False),
        sa.Column("heures", sa.Numeric(precision=4, scale=1), nullable=True),
        sa.Column("reponse", sa.String(length=10), nullable=False),
        sa.Column("repondu_le", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("cree_par", sa.Uuid(), nullable=True),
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
            "(genre = 'physique' AND activite_id IS NOT NULL AND offre_id IS NULL) OR (genre = 'digitale' AND offre_id IS NOT NULL AND plan_id IS NOT NULL)",
            name=op.f("ck_affectations_rattachement"),
        ),
        sa.CheckConstraint(
            "genre IN ('physique', 'digitale')", name=op.f("ck_affectations_genre_valide")
        ),
        sa.CheckConstraint(
            "presence IN ('a_confirmer', 'present', 'absent')",
            name=op.f("ck_affectations_presence_valide"),
        ),
        sa.CheckConstraint(
            "reponse IN ('', 'acceptee', 'refusee')", name=op.f("ck_affectations_reponse_valide")
        ),
        sa.CheckConstraint(
            "statut IN ('proposee', 'acceptee', 'briefee', 'realisee', 'annulee')",
            name=op.f("ck_affectations_statut_valide"),
        ),
        sa.CheckConstraint(
            "heures IS NULL OR (heures >= 0 AND heures <= 24)",
            name=op.f("ck_affectations_heures_valides"),
        ),
        sa.ForeignKeyConstraint(
            ["activite_id"],
            ["activites.id"],
            name=op.f("fk_affectations_activite_id_activites"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["campagne_id"],
            ["campagnes.id"],
            name=op.f("fk_affectations_campagne_id_campagnes"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["offre_id"],
            ["offres_digitales.id"],
            name=op.f("fk_affectations_offre_id_offres_digitales"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["plan_id"],
            ["plans_digitaux.id"],
            name=op.f("fk_affectations_plan_id_plans_digitaux"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["profil_id"],
            ["profils.id"],
            name=op.f("fk_affectations_profil_id_profils"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_affectations")),
    )
    op.create_index(
        "ix_affectations_campagne", "affectations", ["campagne_id", "jour", "id"], unique=False
    )
    op.create_index(
        "ix_affectations_profil", "affectations", ["profil_id", "campagne_id", "jour"], unique=False
    )
    op.create_index(
        "uq_affectations_offre",
        "affectations",
        ["campagne_id", "profil_id", "offre_id"],
        unique=True,
        postgresql_where=sa.text("genre = 'digitale'"),
    )
    op.create_table(
        "releves_digitaux",
        sa.Column("affectation_id", sa.Uuid(), nullable=False),
        sa.Column("campagne_id", sa.Uuid(), nullable=False),
        sa.Column("publie_le", sa.DateTime(timezone=True), nullable=False),
        sa.Column("observe_le", sa.DateTime(timezone=True), nullable=False),
        sa.Column("lien_publication", sa.String(length=1500), nullable=False),
        sa.Column("cle_publication", sa.String(length=1500), nullable=True),
        sa.Column("mesures", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("statut", sa.String(length=8), nullable=False),
        sa.Column("motif_revue", sa.String(length=24), nullable=False),
        sa.Column("soumis_par", sa.Uuid(), nullable=False),
        sa.Column("soumis_le", sa.DateTime(timezone=True), nullable=False),
        sa.Column("relu_par", sa.Uuid(), nullable=True),
        sa.Column("relu_le", sa.DateTime(timezone=True), nullable=True),
        sa.Column("approuve", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "statut IN ('soumis', 'relu', 'rejete')", name=op.f("ck_releves_digitaux_statut_valide")
        ),
        sa.CheckConstraint(
            "observe_le >= publie_le",
            name=op.f("ck_releves_digitaux_observation_apres_publication"),
        ),
        sa.ForeignKeyConstraint(
            ["affectation_id"],
            ["affectations.id"],
            name=op.f("fk_releves_digitaux_affectation_id_affectations"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["campagne_id"],
            ["campagnes.id"],
            name=op.f("fk_releves_digitaux_campagne_id_campagnes"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_releves_digitaux")),
        sa.UniqueConstraint("affectation_id", name=op.f("uq_releves_digitaux_affectation_id")),
        sa.UniqueConstraint(
            "campagne_id", "cle_publication", name="uq_releves_digitaux_publication"
        ),
    )
    op.create_index(
        "ix_releves_digitaux_campagne",
        "releves_digitaux",
        ["campagne_id", "statut", "soumis_le"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_releves_digitaux_campagne", table_name="releves_digitaux")
    op.drop_table("releves_digitaux")
    op.drop_index(
        "uq_affectations_offre",
        table_name="affectations",
        postgresql_where=sa.text("genre = 'digitale'"),
    )
    op.drop_index("ix_affectations_profil", table_name="affectations")
    op.drop_index("ix_affectations_campagne", table_name="affectations")
    op.drop_table("affectations")
    op.drop_table("offres_digitales")
    op.drop_table("plans_digitaux")
    op.drop_table("objectifs_digitaux")
    op.drop_table("membres_campagnes")
    op.drop_index("ix_demandes_acces_statut", table_name="demandes_acces")
    op.drop_table("demandes_acces")
    op.drop_index("ix_contenus_campagne", table_name="contenus")
    op.drop_table("contenus")
    op.drop_index("ix_activites_campagne", table_name="activites")
    op.drop_table("activites")
    op.drop_index(
        "uq_membres_profil_actif",
        table_name="membres",
        postgresql_where=sa.text("profil_id IS NOT NULL AND statut = 'actif'"),
    )
    op.drop_table("membres")
    op.drop_table("campagnes")
    op.drop_table("structures")
    op.drop_table("reglages")
    op.drop_table("profils")
    op.drop_index(op.f("ix_journal_audit_acteur_id"), table_name="journal_audit")
    op.drop_table("journal_audit")
    op.drop_table("compteurs")
