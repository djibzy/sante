"""événements et rapports publics

Révision : 0029
Précédente : 0028
Créée le : 2026-12-25 17:30:47.459169
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0029"
down_revision: str | None = "0028"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "evenements",
        sa.Column("campagne_id", sa.Uuid(), nullable=False),
        sa.Column("espace", sa.String(length=16), nullable=False),
        sa.Column("genre", sa.String(length=12), nullable=False),
        sa.Column("titre", sa.String(length=200), nullable=False),
        sa.Column("description", sa.String(length=600), nullable=False),
        sa.Column("intervenant", sa.String(length=200), nullable=False),
        sa.Column("partenaires", sa.String(length=200), nullable=False),
        sa.Column("jour", sa.Date(), nullable=False),
        sa.Column("heure_debut", sa.Time(), nullable=True),
        sa.Column("heure_fin", sa.Time(), nullable=True),
        sa.Column("lieu", sa.String(length=200), nullable=False),
        sa.Column("lien", sa.String(length=1500), nullable=False),
        sa.Column("places", sa.Integer(), nullable=True),
        sa.Column("statut", sa.String(length=12), nullable=False),
        sa.Column("participants", sa.Integer(), nullable=True),
        sa.Column("participants_petit", sa.Boolean(), nullable=False),
        sa.Column("compte_rendu", sa.String(length=600), nullable=False),
        sa.Column("rediffusion", sa.String(length=1500), nullable=False),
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
            "espace IN ('sensibilisation', 'formation')", name=op.f("ck_evenements_espace_valide")
        ),
        sa.CheckConstraint(
            "genre IN ('webinaire', 'expose', 'live')", name=op.f("ck_evenements_genre_valide")
        ),
        sa.CheckConstraint(
            "statut IN ('brouillon', 'annonce', 'tenu', 'annule')",
            name=op.f("ck_evenements_statut_valide"),
        ),
        sa.CheckConstraint(
            "NOT (participants_petit AND participants IS NOT NULL)",
            name=op.f("ck_evenements_participants_coherents"),
        ),
        sa.CheckConstraint(
            "participants IS NULL OR participants >= 5",
            name=op.f("ck_evenements_pas_de_petit_nombre"),
        ),
        sa.ForeignKeyConstraint(
            ["campagne_id"],
            ["campagnes.id"],
            name=op.f("fk_evenements_campagne_id_campagnes"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_evenements")),
    )
    op.create_index("ix_evenements_campagne", "evenements", ["campagne_id", "jour"], unique=False)
    op.create_index("ix_evenements_jour", "evenements", ["jour"], unique=False)
    op.create_table(
        "rapports_publics",
        sa.Column("campagne_id", sa.Uuid(), nullable=False),
        sa.Column("titre", sa.String(length=200), nullable=False),
        sa.Column("recit", sa.String(length=3000), nullable=False),
        sa.Column("appris", sa.String(length=3000), nullable=False),
        sa.Column("reutiliser", sa.String(length=3000), nullable=False),
        sa.Column("chiffres", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("publie_le", sa.Date(), nullable=True),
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
        sa.ForeignKeyConstraint(
            ["campagne_id"],
            ["campagnes.id"],
            name=op.f("fk_rapports_publics_campagne_id_campagnes"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_rapports_publics")),
        sa.UniqueConstraint("campagne_id", name=op.f("uq_rapports_publics_campagne_id")),
    )
    op.create_table(
        "inscriptions_evenements",
        sa.Column("evenement_id", sa.Uuid(), nullable=False),
        sa.Column("compte_id", sa.Uuid(), nullable=False),
        sa.Column("nom", sa.String(length=120), nullable=False),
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
            ["evenement_id"],
            ["evenements.id"],
            name=op.f("fk_inscriptions_evenements_evenement_id_evenements"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_inscriptions_evenements")),
        sa.UniqueConstraint("evenement_id", "compte_id", name="uq_inscriptions_evenements"),
    )
    op.create_index(
        "ix_inscriptions_evenements_compte", "inscriptions_evenements", ["compte_id"], unique=False
    )


def downgrade() -> None:
    op.drop_index("ix_inscriptions_evenements_compte", table_name="inscriptions_evenements")
    op.drop_table("inscriptions_evenements")
    op.drop_table("rapports_publics")
    op.drop_index("ix_evenements_jour", table_name="evenements")
    op.drop_index("ix_evenements_campagne", table_name="evenements")
    op.drop_table("evenements")
