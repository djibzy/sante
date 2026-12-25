"""Améliorations du guide : questions retirées et remarques, réglages, fiches, images et audio,
déclarations de paiement, parrainage, factures, activité, une note par orateur.

Révision : 0005
Précédente : 0004
Créée le : 2026-12-24 22:21:08.929577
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
        "medias",
        sa.Column("type_mime", sa.String(length=40), nullable=False),
        sa.Column("contenu", sa.LargeBinary(), nullable=False),
        sa.Column("cree_le", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_medias")),
    )
    op.create_table(
        "reglages",
        sa.Column("id", sa.SmallInteger(), autoincrement=False, nullable=False),
        sa.Column("responsable", sa.Text(), server_default="", nullable=False),
        sa.Column("contact", sa.Text(), server_default="", nullable=False),
        sa.Column("conservation", sa.Text(), server_default="", nullable=False),
        sa.Column("conditions_vente", sa.Text(), server_default="", nullable=False),
        sa.Column("emetteur", sa.Text(), server_default="", nullable=False),
        sa.Column("rappels_passes_le", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("id = 1", name=op.f("ck_reglages_une_seule_ligne")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_reglages")),
    )
    op.create_table(
        "factures",
        sa.Column("abonnement_id", sa.Uuid(), nullable=False),
        sa.Column("annee", sa.SmallInteger(), nullable=False),
        sa.Column("rang", sa.Integer(), nullable=False),
        sa.Column("emise_le", sa.DateTime(timezone=True), nullable=False),
        sa.Column("emetteur", sa.Text(), nullable=False),
        sa.Column("ecole", sa.String(length=160), nullable=False),
        sa.Column("places", sa.Integer(), nullable=False),
        sa.Column("prix_par_etudiant_fcfa", sa.Integer(), nullable=False),
        sa.Column("fin", sa.Date(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["abonnement_id"],
            ["abonnements.id"],
            name=op.f("fk_factures_abonnement_id_abonnements"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_factures")),
        sa.UniqueConstraint("annee", "rang", name="uq_factures_numero"),
    )
    op.create_index(op.f("ix_factures_abonnement_id"), "factures", ["abonnement_id"], unique=False)
    op.create_table(
        "fiches",
        sa.Column("promotion_id", sa.Uuid(), nullable=False),
        sa.Column("titre", sa.String(length=160), nullable=False),
        sa.Column("contenu", sa.Text(), nullable=False),
        sa.Column("statut", sa.String(length=20), nullable=False),
        sa.Column("remarque", sa.String(length=500), server_default="", nullable=False),
        sa.Column("relue_par", sa.String(length=120), server_default="", nullable=False),
        sa.Column("relue_le", sa.DateTime(timezone=True), nullable=True),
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
            "statut IN ('brouillon', 'relue', 'publiee')", name=op.f("ck_fiches_statut_valide")
        ),
        sa.ForeignKeyConstraint(
            ["promotion_id"],
            ["promotions.id"],
            name=op.f("fk_fiches_promotion_id_promotions"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_fiches")),
    )
    op.create_index(op.f("ix_fiches_promotion_id"), "fiches", ["promotion_id"], unique=False)
    op.create_table(
        "activites",
        sa.Column("inscription_id", sa.Uuid(), nullable=False),
        sa.Column("semaine", sa.Date(), nullable=False),
        sa.ForeignKeyConstraint(
            ["inscription_id"],
            ["inscriptions.id"],
            name=op.f("fk_activites_inscription_id_inscriptions"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("inscription_id", "semaine", name=op.f("pk_activites")),
    )
    op.create_index(op.f("ix_activites_semaine"), "activites", ["semaine"], unique=False)
    op.create_table(
        "declarations_paiement",
        sa.Column("inscription_id", sa.Uuid(), nullable=False),
        sa.Column("moyen", sa.String(length=20), nullable=False),
        sa.Column("reference", sa.String(length=80), nullable=False),
        sa.Column("statut", sa.String(length=20), nullable=False),
        sa.Column("motif", sa.String(length=300), server_default="", nullable=False),
        sa.Column("declaree_le", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "moyen IN ('orange_money', 'moov_money', 'wave', 'especes', 'virement', 'offert')",
            name=op.f("ck_declarations_paiement_moyen_valide"),
        ),
        sa.CheckConstraint(
            "statut IN ('en_attente', 'confirmee', 'refusee')",
            name=op.f("ck_declarations_paiement_statut_valide"),
        ),
        sa.ForeignKeyConstraint(
            ["inscription_id"],
            ["inscriptions.id"],
            name=op.f("fk_declarations_paiement_inscription_id_inscriptions"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_declarations_paiement")),
    )
    op.create_index(
        op.f("ix_declarations_paiement_inscription_id"),
        "declarations_paiement",
        ["inscription_id"],
        unique=False,
    )
    op.create_index(
        "uq_declarations_paiement_en_attente",
        "declarations_paiement",
        ["inscription_id"],
        unique=True,
        postgresql_where=sa.text("statut = 'en_attente'"),
    )
    op.add_column(
        "inscriptions",
        sa.Column("conditions_acceptees_le", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column("inscriptions", sa.Column("active_le", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "inscriptions",
        sa.Column("relances", sa.Boolean(), server_default=sa.text("true"), nullable=False),
    )
    op.add_column("inscriptions", sa.Column("code_parrain", sa.String(length=12), nullable=True))
    op.add_column("inscriptions", sa.Column("parrain_id", sa.Uuid(), nullable=True))
    op.add_column(
        "inscriptions", sa.Column("parrainage_compte_le", sa.DateTime(timezone=True), nullable=True)
    )
    op.create_index(
        op.f("ix_inscriptions_parrain_id"), "inscriptions", ["parrain_id"], unique=False
    )
    op.create_unique_constraint(
        op.f("uq_inscriptions_code_parrain"), "inscriptions", ["code_parrain"]
    )
    op.create_foreign_key(
        op.f("fk_inscriptions_parrain_id_inscriptions"),
        "inscriptions",
        "inscriptions",
        ["parrain_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.add_column("orateurs", sa.Column("note", sa.SmallInteger(), nullable=True))
    op.add_column(
        "orateurs", sa.Column("appreciation", sa.Text(), server_default="", nullable=False)
    )
    op.create_check_constraint(
        op.f("ck_orateurs_note_sur_vingt"), "orateurs", "note IS NULL OR note BETWEEN 0 AND 20"
    )
    op.add_column("promotions", sa.Column("archivee_le", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "promotions",
        sa.Column("jours_parrainage", sa.SmallInteger(), server_default="0", nullable=False),
    )
    op.add_column(
        "questions", sa.Column("theme", sa.String(length=80), server_default="", nullable=False)
    )
    op.add_column("questions", sa.Column("cas", sa.Text(), server_default="", nullable=False))
    op.add_column("questions", sa.Column("image_id", sa.Uuid(), nullable=True))
    op.add_column(
        "questions",
        sa.Column("image_description", sa.String(length=300), server_default="", nullable=False),
    )
    op.add_column("questions", sa.Column("audio_id", sa.Uuid(), nullable=True))
    op.add_column("questions", sa.Column("audio_bambara_id", sa.Uuid(), nullable=True))
    op.add_column("questions", sa.Column("fiche_id", sa.Uuid(), nullable=True))
    op.add_column(
        "questions", sa.Column("remarque", sa.String(length=500), server_default="", nullable=False)
    )
    op.add_column("questions", sa.Column("retiree_le", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "questions",
        sa.Column("motif_retrait", sa.String(length=300), server_default="", nullable=False),
    )
    op.create_index(
        op.f("ix_questions_audio_bambara_id"), "questions", ["audio_bambara_id"], unique=False
    )
    op.create_index(op.f("ix_questions_audio_id"), "questions", ["audio_id"], unique=False)
    op.create_index(op.f("ix_questions_fiche_id"), "questions", ["fiche_id"], unique=False)
    op.create_index(op.f("ix_questions_image_id"), "questions", ["image_id"], unique=False)
    op.create_foreign_key(
        op.f("fk_questions_fiche_id_fiches"),
        "questions",
        "fiches",
        ["fiche_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        op.f("fk_questions_audio_bambara_id_medias"),
        "questions",
        "medias",
        ["audio_bambara_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        op.f("fk_questions_audio_id_medias"),
        "questions",
        "medias",
        ["audio_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        op.f("fk_questions_image_id_medias"),
        "questions",
        "medias",
        ["image_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.add_column("tentatives", sa.Column("envoi_id", sa.Uuid(), nullable=True))


def downgrade() -> None:
    op.drop_column("tentatives", "envoi_id")
    op.drop_constraint(op.f("fk_questions_image_id_medias"), "questions", type_="foreignkey")
    op.drop_constraint(op.f("fk_questions_audio_id_medias"), "questions", type_="foreignkey")
    op.drop_constraint(
        op.f("fk_questions_audio_bambara_id_medias"), "questions", type_="foreignkey"
    )
    op.drop_constraint(op.f("fk_questions_fiche_id_fiches"), "questions", type_="foreignkey")
    op.drop_index(op.f("ix_questions_image_id"), table_name="questions")
    op.drop_index(op.f("ix_questions_fiche_id"), table_name="questions")
    op.drop_index(op.f("ix_questions_audio_id"), table_name="questions")
    op.drop_index(op.f("ix_questions_audio_bambara_id"), table_name="questions")
    op.drop_column("questions", "motif_retrait")
    op.drop_column("questions", "retiree_le")
    op.drop_column("questions", "remarque")
    op.drop_column("questions", "fiche_id")
    op.drop_column("questions", "audio_bambara_id")
    op.drop_column("questions", "audio_id")
    op.drop_column("questions", "image_description")
    op.drop_column("questions", "image_id")
    op.drop_column("questions", "cas")
    op.drop_column("questions", "theme")
    op.drop_column("promotions", "jours_parrainage")
    op.drop_column("promotions", "archivee_le")
    op.drop_constraint(op.f("ck_orateurs_note_sur_vingt"), "orateurs", type_="check")
    op.drop_column("orateurs", "appreciation")
    op.drop_column("orateurs", "note")
    op.drop_constraint(
        op.f("fk_inscriptions_parrain_id_inscriptions"), "inscriptions", type_="foreignkey"
    )
    op.drop_constraint(op.f("uq_inscriptions_code_parrain"), "inscriptions", type_="unique")
    op.drop_index(op.f("ix_inscriptions_parrain_id"), table_name="inscriptions")
    op.drop_column("inscriptions", "parrainage_compte_le")
    op.drop_column("inscriptions", "parrain_id")
    op.drop_column("inscriptions", "code_parrain")
    op.drop_column("inscriptions", "relances")
    op.drop_column("inscriptions", "active_le")
    op.drop_column("inscriptions", "conditions_acceptees_le")
    op.drop_index(
        "uq_declarations_paiement_en_attente",
        table_name="declarations_paiement",
        postgresql_where=sa.text("statut = 'en_attente'"),
    )
    op.drop_index(
        op.f("ix_declarations_paiement_inscription_id"), table_name="declarations_paiement"
    )
    op.drop_table("declarations_paiement")
    op.drop_index(op.f("ix_activites_semaine"), table_name="activites")
    op.drop_table("activites")
    op.drop_index(op.f("ix_fiches_promotion_id"), table_name="fiches")
    op.drop_table("fiches")
    op.drop_index(op.f("ix_factures_abonnement_id"), table_name="factures")
    op.drop_table("factures")
    op.drop_table("reglages")
    op.drop_table("medias")
