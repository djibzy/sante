"""Fiches, photos de diplômes, annonces, canal, réglages, équipe et journal.

Révision : 0001
Précédente : aucune
Créée le : 2026-12-22 01:58:06.526119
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
        "limites_debit",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("nom", sa.String(length=40), nullable=False),
        sa.Column("cle", sa.String(length=80), nullable=False),
        sa.Column("instant", sa.Double(), nullable=False),
        sa.Column("expire", sa.Double(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_limites_debit")),
    )
    op.create_index(op.f("ix_limites_debit_expire"), "limites_debit", ["expire"], unique=False)
    op.create_index(
        "ix_limites_debit_origine", "limites_debit", ["nom", "cle", "instant"], unique=False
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
            "role IN ('professionnels:admin', 'professionnels:moderateur')",
            name=op.f("ck_membres_equipe_role_valide"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_membres_equipe")),
        sa.UniqueConstraint("compte_id", "role", name="uq_membres_equipe_role"),
    )
    op.create_table(
        "profils",
        sa.Column("compte_id", sa.Uuid(), nullable=False),
        sa.Column("numero", sa.Integer(), sa.Identity(always=False, start=1), nullable=False),
        sa.Column("nom", sa.String(length=120), nullable=False),
        sa.Column("metier", sa.String(length=20), nullable=False),
        sa.Column("specialite", sa.String(length=120), nullable=False),
        sa.Column("lieu_travail", sa.String(length=160), nullable=False),
        sa.Column("service", sa.String(length=120), nullable=False),
        sa.Column("ville", sa.String(length=80), nullable=False),
        sa.Column("numero_ordre", sa.String(length=40), nullable=False),
        sa.Column("statut", sa.String(length=20), nullable=False),
        sa.Column("motif", sa.String(length=300), nullable=False),
        sa.Column("demande_le", sa.DateTime(timezone=True), nullable=False),
        sa.Column("decide_le", sa.DateTime(timezone=True), nullable=True),
        sa.Column("decide_par", sa.Uuid(), nullable=True),
        sa.Column("alertes_emploi", sa.Boolean(), nullable=False),
        sa.Column("alertes_formation", sa.Boolean(), nullable=False),
        sa.Column("notice_version", sa.String(length=20), nullable=False),
        sa.Column("notice_acceptee_le", sa.DateTime(timezone=True), nullable=False),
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
            "metier IN ('infirmier', 'sage_femme', 'medecin', 'pharmacien', 'technicien', 'aide_soignant', 'autre')",
            name=op.f("ck_profils_metier_valide"),
        ),
        sa.CheckConstraint(
            "statut IN ('en_attente', 'valide', 'refuse', 'suspendu')",
            name=op.f("ck_profils_statut_valide"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_profils")),
        sa.UniqueConstraint("compte_id", name=op.f("uq_profils_compte_id")),
        sa.UniqueConstraint("numero", name=op.f("uq_profils_numero")),
    )
    op.create_table(
        "reglages",
        sa.Column("id", sa.Integer(), autoincrement=False, nullable=False),
        sa.Column("depots_ouverts", sa.Boolean(), nullable=False),
        sa.Column("lien_telegram", sa.String(length=200), nullable=False),
        sa.Column("responsable", sa.String(length=160), nullable=False),
        sa.Column("contact", sa.String(length=160), nullable=False),
        sa.CheckConstraint("id = 1", name=op.f("ck_reglages_ligne_unique")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_reglages")),
    )
    op.create_table(
        "annonces",
        sa.Column("type", sa.String(length=20), nullable=False),
        sa.Column("statut", sa.String(length=20), nullable=False),
        sa.Column("titre", sa.String(length=160), nullable=False),
        sa.Column("structure", sa.String(length=160), nullable=False),
        sa.Column("lieu", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("contact", sa.String(length=200), nullable=False),
        sa.Column("contrat", sa.String(length=60), nullable=False),
        sa.Column("cout_fcfa", sa.Integer(), nullable=True),
        sa.Column("debut_le", sa.Date(), nullable=True),
        sa.Column("date_limite", sa.Date(), nullable=False),
        sa.Column("metiers", postgresql.ARRAY(sa.String(length=20)), nullable=False),
        sa.Column("auteur_id", sa.Uuid(), nullable=True),
        sa.Column("motif", sa.String(length=300), nullable=False),
        sa.Column("publiee_le", sa.DateTime(timezone=True), nullable=True),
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
            "statut IN ('proposee', 'publiee', 'refusee', 'retiree')",
            name=op.f("ck_annonces_statut_valide"),
        ),
        sa.CheckConstraint("type IN ('emploi', 'formation')", name=op.f("ck_annonces_type_valide")),
        sa.CheckConstraint(
            "cout_fcfa IS NULL OR cout_fcfa >= 0", name=op.f("ck_annonces_cout_positif")
        ),
        sa.ForeignKeyConstraint(
            ["auteur_id"],
            ["profils.id"],
            name=op.f("fk_annonces_auteur_id_profils"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_annonces")),
    )
    op.create_index(op.f("ix_annonces_auteur_id"), "annonces", ["auteur_id"], unique=False)
    op.create_index(op.f("ix_annonces_statut"), "annonces", ["statut"], unique=False)
    op.create_table(
        "messages",
        sa.Column("auteur_id", sa.Uuid(), nullable=True),
        sa.Column("texte", sa.Text(), nullable=False),
        sa.Column("retire_le", sa.DateTime(timezone=True), nullable=True),
        sa.Column("signale", sa.Boolean(), server_default=sa.text("false"), nullable=False),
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
        sa.ForeignKeyConstraint(
            ["auteur_id"],
            ["profils.id"],
            name=op.f("fk_messages_auteur_id_profils"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_messages")),
    )
    op.create_index(op.f("ix_messages_auteur_id"), "messages", ["auteur_id"], unique=False)
    op.create_table(
        "photos_diplomes",
        sa.Column("profil_id", sa.Uuid(), nullable=False),
        sa.Column("contenu", sa.LargeBinary(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["profil_id"],
            ["profils.id"],
            name=op.f("fk_photos_diplomes_profil_id_profils"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_photos_diplomes")),
    )
    op.create_index(
        op.f("ix_photos_diplomes_profil_id"), "photos_diplomes", ["profil_id"], unique=False
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_photos_diplomes_profil_id"), table_name="photos_diplomes")
    op.drop_table("photos_diplomes")
    op.drop_index(op.f("ix_messages_auteur_id"), table_name="messages")
    op.drop_table("messages")
    op.drop_index(op.f("ix_annonces_statut"), table_name="annonces")
    op.drop_index(op.f("ix_annonces_auteur_id"), table_name="annonces")
    op.drop_table("annonces")
    op.drop_table("reglages")
    op.drop_table("profils")
    op.drop_table("membres_equipe")
    op.drop_index("ix_limites_debit_origine", table_name="limites_debit")
    op.drop_index(op.f("ix_limites_debit_expire"), table_name="limites_debit")
    op.drop_table("limites_debit")
    op.drop_index(op.f("ix_journal_audit_acteur_id"), table_name="journal_audit")
    op.drop_table("journal_audit")
