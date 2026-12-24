"""Routes de l'API : public (aucun compte), vérification (annuaire:verificateur) et gestion
(annuaire:admin)."""

from dataclasses import dataclass, field
from typing import Any

from fastapi import HTTPException, Request, status
from sqlalchemy import cast, func, or_
from sqlalchemy.dialects.postgresql import JSONPATH
from sqlalchemy.ext.asyncio import AsyncSession

from annuaire.config import ROLE_ADMIN_ANNUAIRE, ROLE_VERIFICATEUR, ParametresAnnuaire
from annuaire.models import Centre, JournalAudit
from annuaire.referentiel import (
    MOTS_DE_NUIT,
    extraire_commune,
    sans_arret_en_nuit,
    services_du_mot,
    simplifier,
    types_du_mot,
)
from socle.audit import journaliser
from socle.security import Principal, exiger_role, exiger_un_role

GESTION = exiger_role(ROLE_ADMIN_ANNUAIRE)
VERIFICATION = exiger_un_role(ROLE_ADMIN_ANNUAIRE, ROLE_VERIFICATEUR)
# Les petits mots d'une recherche dictée ou tapée comme on parle.
SANS_INTERET = {
    *("a", "au", "aux", "avec", "chez", "d", "dans", "de", "des", "du", "en", "et"),
    *("l", "la", "le", "les", "pour", "un", "une"),
    *("cherche", "je", "ou", "ouvert", "ouverte", "ouverts", "ouvertes", "trouver"),
}


def parametres(request: Request) -> ParametresAnnuaire:
    valeur: ParametresAnnuaire = request.app.state.parametres
    return valeur


def introuvable(quoi: str) -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, f"{quoi} introuvable")


def _contient(colonne: Any, mot: str) -> Any:
    echappe = mot.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return func.immutable_unaccent(func.lower(colonne)).like(f"%{echappe}%", escape="\\")


def ouvert_la_nuit() -> Any:
    """Jamais fermé, ou ouvert au moins un soir jusqu'au lendemain."""
    apres_minuit = "$[*] ? (@.ferme < @.ouvre)"
    return or_(
        Centre.toujours_ouvert,
        func.jsonb_path_exists(Centre.horaires, cast(apres_minuit, JSONPATH)),
    )


@dataclass
class Demande:
    """Une recherche tapée comme on parle, comprise."""

    filtres: list[Any] = field(default_factory=list)
    services: list[str] = field(default_factory=list)  # les besoins reconnus
    commune: str | None = None
    nuit: bool = False


def comprendre(texte: str) -> Demande:
    """Chaque mot doit désigner le nom, le quartier, le repère, le type ou un service. « garde » et
    « nuit » trouvent aussi les centres ouverts la nuit, « commune 3 » la commune."""
    demande = Demande()
    reste, demande.commune = extraire_commune(sans_arret_en_nuit(simplifier(texte)))
    if demande.commune:
        demande.filtres.append(Centre.commune == demande.commune)
    mots = [m.strip(".?!;:") for m in reste.replace("'", " ").replace(",", " ").split()]
    for mot in mots[:8]:
        if not mot or mot in SANS_INTERET:
            continue
        services = services_du_mot(mot)
        demande.services += [s for s in services if s not in demande.services]
        sens = [
            _contient(Centre.nom, mot),
            _contient(Centre.quartier, mot),
            _contient(Centre.repere, mot),
            Centre.type.in_(types_du_mot(mot)),
            Centre.services.overlap(services),
        ]
        if mot in MOTS_DE_NUIT:
            demande.nuit = True
            sens.append(ouvert_la_nuit())
        demande.filtres.append(or_(*sens))
    return demande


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
