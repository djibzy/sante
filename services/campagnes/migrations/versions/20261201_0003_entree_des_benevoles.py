"""Entrée des bénévoles en nombre : la demande nomme sa campagne, porte le numéro du compte, la
fiche proposée et les engagements pris ; une campagne ouvre ou ferme son recrutement ; une
fiche vidée à la demande de la personne est marquée.

Révision : 0003
Précédente : 0002
Créée le : 2026-12-01 20:57:13.466036
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "campagnes",
        sa.Column(
            "recrutement_ouvert", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
    )
    op.add_column("demandes_acces", sa.Column("campagne_id", sa.Uuid(), nullable=True))
    op.add_column(
        "demandes_acces",
        sa.Column("telephone", sa.String(length=20), server_default="", nullable=False),
    )
    op.add_column(
        "demandes_acces", sa.Column("fiche", postgresql.JSONB(astext_type=sa.Text()), nullable=True)
    )
    op.add_column(
        "demandes_acces",
        sa.Column("charte_version", sa.String(length=40), server_default="", nullable=False),
    )
    op.add_column(
        "demandes_acces",
        sa.Column("charte_empreinte", sa.String(length=64), server_default="", nullable=False),
    )
    op.add_column(
        "demandes_acces",
        sa.Column(
            "majorite_declaree", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
    )
    op.create_index("ix_demandes_acces_campagne", "demandes_acces", ["campagne_id"], unique=False)
    op.create_foreign_key(
        op.f("fk_demandes_acces_campagne_id_campagnes"),
        "demandes_acces",
        "campagnes",
        ["campagne_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.add_column("profils", sa.Column("efface_le", sa.DateTime(timezone=True), nullable=True))
    op.create_index("ix_profils_telephone", "profils", ["telephone"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_profils_telephone", table_name="profils")
    op.drop_column("profils", "efface_le")
    op.drop_constraint(
        op.f("fk_demandes_acces_campagne_id_campagnes"), "demandes_acces", type_="foreignkey"
    )
    op.drop_index("ix_demandes_acces_campagne", table_name="demandes_acces")
    op.drop_column("demandes_acces", "majorite_declaree")
    op.drop_column("demandes_acces", "charte_empreinte")
    op.drop_column("demandes_acces", "charte_version")
    op.drop_column("demandes_acces", "fiche")
    op.drop_column("demandes_acces", "telephone")
    op.drop_column("demandes_acces", "campagne_id")
    op.drop_column("campagnes", "recrutement_ouvert")
