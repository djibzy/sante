"""Améliorations du guide : relecture des produits, contrôle des boutiques, zones et heures, mode et
suivi par boutique, produit manquant, notes, signalements, rappels.

Révision : 0003
Précédente : 0002
Créée le : 2026-12-24 22:30:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

STATUT = "ck_sous_commandes_statut_valide"


def _texte(nom: str, longueur: int) -> sa.Column[str]:
    return sa.Column(nom, sa.String(length=longueur), server_default="", nullable=False)


def _entier(nom: str) -> sa.Column[int]:
    return sa.Column(nom, sa.Integer(), server_default="0", nullable=False)


def _liste(nom: str) -> sa.Column[object]:
    return sa.Column(
        nom, postgresql.JSONB(astext_type=sa.Text()), server_default="[]", nullable=False
    )


def upgrade() -> None:
    for colonne in (
        _liste("zones_livraison"),
        _texte("ouvre_a", 5),
        _texte("ferme_a", 5),
        _liste("jours_fermes"),
        sa.Column("relecture", sa.Boolean(), server_default=sa.true(), nullable=False),
        _texte("rccm", 60),
        sa.Column("visitee_le", sa.Date(), nullable=True),
        _texte("controlee_par", 120),
        _texte("note_controle", 500),
        _entier("notes_somme"),
        _entier("notes_nombre"),
    ):
        op.add_column("boutiques", colonne)
    op.execute("UPDATE boutiques SET relecture = false WHERE source = 'bibou'")

    op.add_column(
        "produits", sa.Column("est_relu", sa.Boolean(), server_default=sa.false(), nullable=False)
    )
    # Ce qui se vend déjà continue de se vendre.
    op.execute("UPDATE produits SET est_relu = true")

    op.add_column(
        "lignes", sa.Column("retiree", sa.Boolean(), server_default=sa.false(), nullable=False)
    )

    op.add_column("sous_commandes", sa.Column("mode", sa.String(length=20), nullable=True))
    op.execute(
        "UPDATE sous_commandes SET mode = commandes.mode FROM commandes "
        "WHERE commandes.id = sous_commandes.commande_id"
    )
    op.alter_column("sous_commandes", "mode", nullable=False)
    op.add_column("sous_commandes", _texte("zone", 60))
    op.add_column("sous_commandes", sa.Column("note", sa.Integer(), nullable=True))
    for nom in ("rappel_le", "alerte_le"):
        op.add_column("sous_commandes", sa.Column(nom, sa.DateTime(timezone=True), nullable=True))
    op.create_check_constraint(
        op.f("ck_sous_commandes_mode_valide"), "sous_commandes", "mode IN ('livraison', 'retrait')"
    )
    op.create_check_constraint(
        op.f("ck_sous_commandes_note_valide"), "sous_commandes", "note BETWEEN 1 AND 5"
    )
    op.drop_constraint(op.f(STATUT), "sous_commandes", type_="check")
    op.create_check_constraint(
        op.f(STATUT),
        "sous_commandes",
        "statut IN ('recue', 'prete', 'en_livraison', 'remise', 'annulee')",
    )

    op.create_table(
        "signalements",
        sa.Column("produit_id", sa.Uuid(), nullable=False),
        sa.Column("motif", sa.String(length=20), nullable=False),
        sa.Column("traite_le", sa.DateTime(timezone=True), nullable=True),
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
            "motif IN ('medicament', 'promesse', 'trompeur', 'interdit')",
            name=op.f("ck_signalements_motif_valide"),
        ),
        sa.ForeignKeyConstraint(
            ["produit_id"],
            ["produits.id"],
            name=op.f("fk_signalements_produit_id_produits"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_signalements")),
    )
    op.create_index(
        op.f("ix_signalements_produit_id"), "signalements", ["produit_id"], unique=False
    )


def downgrade() -> None:
    op.drop_table("signalements")
    # Une commande partie en livraison redevient « prête ».
    op.execute("UPDATE sous_commandes SET statut = 'prete' WHERE statut = 'en_livraison'")
    op.drop_constraint(op.f(STATUT), "sous_commandes", type_="check")
    op.create_check_constraint(
        op.f(STATUT), "sous_commandes", "statut IN ('recue', 'prete', 'remise', 'annulee')"
    )
    # Les contraintes de « mode » et de « note » partent avec leur colonne.
    for nom in ("alerte_le", "rappel_le", "note", "zone", "mode"):
        op.drop_column("sous_commandes", nom)
    op.drop_column("lignes", "retiree")
    op.drop_column("produits", "est_relu")
    for nom in (
        "notes_nombre",
        "notes_somme",
        "note_controle",
        "controlee_par",
        "visitee_le",
        "rccm",
        "relecture",
        "jours_fermes",
        "ferme_a",
        "ouvre_a",
        "zones_livraison",
    ):
        op.drop_column("boutiques", nom)
