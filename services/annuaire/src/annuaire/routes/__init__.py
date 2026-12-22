"""Routes de l'API : public (aucun compte), vérification (annuaire:verificateur) et gestion
(annuaire:admin)."""

from typing import Any

from fastapi import HTTPException, Request, status
from sqlalchemy import func, or_
from sqlalchemy.ext.asyncio import AsyncSession

from annuaire.config import ROLE_ADMIN_ANNUAIRE, ROLE_VERIFICATEUR, ParametresAnnuaire
from annuaire.models import Centre, JournalAudit
from annuaire.referentiel import services_du_mot, simplifier, types_du_mot
from socle.audit import journaliser
from socle.security import Principal, exiger_role, exiger_un_role

GESTION = exiger_role(ROLE_ADMIN_ANNUAIRE)
VERIFICATION = exiger_un_role(ROLE_ADMIN_ANNUAIRE, ROLE_VERIFICATEUR)
# Les petits mots d'une recherche dictée ou tapée comme on parle.
SANS_INTERET = {
    *("a", "au", "aux", "avec", "chez", "d", "dans", "de", "des", "du", "en", "et"),
    *("l", "la", "le", "les", "pour", "un", "une"),
}


def parametres(request: Request) -> ParametresAnnuaire:
    valeur: ParametresAnnuaire = request.app.state.parametres
    return valeur


def introuvable(quoi: str) -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, f"{quoi} introuvable")


def _contient(colonne: Any, mot: str) -> Any:
    echappe = mot.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return func.immutable_unaccent(func.lower(colonne)).like(f"%{echappe}%", escape="\\")


def filtres_du_texte(texte: str) -> list[Any]:
    """Chaque mot doit désigner le nom, le quartier, le repère, le type ou un service."""
    mots = [m for m in simplifier(texte).replace("'", " ").replace(",", " ").split()]
    return [
        or_(
            _contient(Centre.nom, mot),
            _contient(Centre.quartier, mot),
            _contient(Centre.repere, mot),
            Centre.type.in_(types_du_mot(mot)),
            Centre.services.overlap(services_du_mot(mot)),
        )
        for mot in mots[:8]
        if mot not in SANS_INTERET
    ]


def tracer(
    session: AsyncSession,
    principal: Principal,
    action: str,
    objet_type: str,
    objet_id: object,
    **details: Any,
) -> None:
    """Sans adresse IP : le compte suffit à dire qui a agi."""
    journaliser(
        session,
        JournalAudit,
        action=action,
        acteur_id=principal.id,
        objet_type=objet_type,
        objet_id=objet_id,
        details=details,
    )
