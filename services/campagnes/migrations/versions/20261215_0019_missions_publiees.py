"""Missions publiées : longue durée, plusieurs par jour, auteur et accord.

`plans_digitaux.fin` : le dernier jour d'une mission de longue durée (vide : un seul jour).
La contrainte « un plan par jour » tombe : plusieurs missions peuvent couvrir le même jour.
`plans_digitaux.auteur_id`, `auteur_role`, `valide_par`, `valide_le` : qui a publié, qui a donné
l'accord. Le statut « a_valider » attend l'accord du propriétaire.
`structures.validation_proprietaire` : la direction de cette organisation publie après l'accord
du propriétaire (faux par défaut : elle publie seule, comme avant).

Révision : 0019
Précédente : 0018
Créée le : 2026-12-15 22:30:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0019"
down_revision: str | None = "0018"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

STATUTS = "statut IN ('brouillon', 'a_valider', 'publie', 'ferme')"
STATUTS_AVANT = "statut IN ('brouillon', 'publie', 'ferme')"


def upgrade() -> None:
    op.add_column("plans_digitaux", sa.Column("fin", sa.Date(), nullable=True))
    op.add_column("plans_digitaux", sa.Column("auteur_id", sa.Uuid(), nullable=True))
    op.add_column(
        "plans_digitaux",
        sa.Column("auteur_role", sa.String(length=24), server_default="", nullable=False),
    )
    op.add_column("plans_digitaux", sa.Column("valide_par", sa.Uuid(), nullable=True))
    op.add_column(
        "plans_digitaux", sa.Column("valide_le", sa.DateTime(timezone=True), nullable=True)
    )
    op.drop_constraint(op.f("uq_plans_digitaux_jour"), "plans_digitaux", type_="unique")
    op.create_index(
        "ix_plans_digitaux_campagne_jour", "plans_digitaux", ["campagne_id", "jour"], unique=False
    )
    op.create_check_constraint(
        op.f("ck_plans_digitaux_duree"), "plans_digitaux", "fin IS NULL OR fin >= jour"
    )
    op.drop_constraint(op.f("ck_plans_digitaux_statut_valide"), "plans_digitaux", type_="check")
    op.create_check_constraint(op.f("ck_plans_digitaux_statut_valide"), "plans_digitaux", STATUTS)
    op.add_column(
        "structures",
        sa.Column(
            "validation_proprietaire",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_column("structures", "validation_proprietaire")
    # Une mission en attente d'accord redevient un brouillon.
    op.execute("UPDATE plans_digitaux SET statut = 'brouillon' WHERE statut = 'a_valider'")
    op.drop_constraint(op.f("ck_plans_digitaux_statut_valide"), "plans_digitaux", type_="check")
    op.create_check_constraint(
        op.f("ck_plans_digitaux_statut_valide"), "plans_digitaux", STATUTS_AVANT
    )
    op.drop_constraint(op.f("ck_plans_digitaux_duree"), "plans_digitaux", type_="check")
    op.drop_index("ix_plans_digitaux_campagne_jour", table_name="plans_digitaux")
    # Échoue si deux missions partagent un jour : à départager à la main avant de redescendre.
    op.create_unique_constraint(
        op.f("uq_plans_digitaux_jour"), "plans_digitaux", ["campagne_id", "jour"]
    )
    op.drop_column("plans_digitaux", "valide_le")
    op.drop_column("plans_digitaux", "valide_par")
    op.drop_column("plans_digitaux", "auteur_role")
    op.drop_column("plans_digitaux", "auteur_id")
    op.drop_column("plans_digitaux", "fin")
