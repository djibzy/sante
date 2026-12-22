"""Le catalogue public des formations. Les annonces déjà écrites restent entre membres : leur
contact n'a pas été donné pour être public.

Révision : 0003
Précédente : 0002
Créée le : 2026-12-22 20:40:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

THEMES = (
    "'soins', 'urgences', 'mere_enfant', 'medicaments', 'laboratoire', 'hygiene', 'prevention', "
    "'gestion', 'numerique', 'autre'"
)


def upgrade() -> None:
    for nom, defaut in (
        ("publique", sa.false()),
        ("en_ligne", sa.false()),
        ("inscriptions_ouvertes", sa.true()),
    ):
        op.add_column(
            "annonces", sa.Column(nom, sa.Boolean(), server_default=defaut, nullable=False)
        )
    for nom, taille in (("theme", 20), ("ville", 80), ("lien", 300)):
        op.add_column(
            "annonces", sa.Column(nom, sa.String(taille), server_default="", nullable=False)
        )
    op.add_column("annonces", sa.Column("fin_le", sa.Date(), nullable=True))
    op.alter_column("annonces", "date_limite", existing_type=sa.Date(), nullable=True)
    op.create_check_constraint(
        op.f("ck_annonces_theme_valide"), "annonces", f"theme IN ('', {THEMES})"
    )
    op.create_check_constraint(
        op.f("ck_annonces_publique_formation"), "annonces", "NOT publique OR type = 'formation'"
    )


def downgrade() -> None:
    op.drop_constraint(op.f("ck_annonces_publique_formation"), "annonces", type_="check")
    op.drop_constraint(op.f("ck_annonces_theme_valide"), "annonces", type_="check")
    # Une formation « bientôt » n'a pas de date limite : la plus prudente est celle de l'annonce.
    op.execute("UPDATE annonces SET date_limite = cree_le::date WHERE date_limite IS NULL")
    op.alter_column("annonces", "date_limite", existing_type=sa.Date(), nullable=False)
    for nom in (
        "fin_le",
        "lien",
        "ville",
        "theme",
        "inscriptions_ouvertes",
        "en_ligne",
        "publique",
    ):
        op.drop_column("annonces", nom)
