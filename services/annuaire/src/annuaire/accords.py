"""Ce que l'annuaire montre à la direction : les fiches à approuver, les brouillons à finir, les
erreurs signalées. Voir `socle.publication`."""

from typing import Any

from fastapi import Request
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from annuaire.models import Centre, DemandePublication, JournalAudit, Signalement, StatutCentre
from annuaire.referentiel import COMMUNES, SERVICES, TYPES
from annuaire.schemas import Verification
from socle.publication import (
    EN_ATTENTE,
    Accords,
    Apercu,
    Brouillon,
    File,
    Geste,
    Ligne,
    premiers_auteurs,
)
from socle.security import Principal

GENRE = "annuaire:fiche"
JOURS = ("Lun", "Mar", "Mer", "Jeu", "Ven", "Sam", "Dim")
MODES = {"telephone": "Au téléphone", "sur_place": "Sur place"}


def _horaires(jours: list[dict[str, str] | None]) -> str:
    return ", ".join(
        f"{nom} {h['ouvre']}-{h['ferme']}"
        for nom, h in zip(JOURS, jours, strict=False)
        if h is not None
    )


def _lisible(fiche: dict[str, Any]) -> dict[str, str]:
    ouvert = "Jour et nuit" if fiche["toujours_ouvert"] else _horaires(fiche["horaires"])
    position = f"{fiche['latitude']}, {fiche['longitude']}" if fiche["latitude"] else ""
    return {
        "Nom": fiche["nom"],
        "Type": TYPES.get(fiche["type"], fiche["type"]),
        "Lieu": f"{fiche['quartier']}, {COMMUNES.get(fiche['commune'], fiche['commune'])}",
        "Repère": fiche["repere"],
        "Téléphone": " / ".join(t for t in (fiche["telephone"], fiche["telephone_2"]) if t),
        "Horaires": ouvert + (", fermé les jours fériés" if fiche["ferme_les_feries"] else ""),
        "Services": ", ".join(SERVICES[s].nom if s in SERVICES else s for s in fiche["services"]),
        "Position": position,
    }


async def _apercu(session: AsyncSession, demande: DemandePublication) -> Apercu | None:
    centre = await session.get(Centre, demande.objet_id)
    if centre is None:
        return None
    saisie = Verification.model_validate(demande.corps)
    fiche = saisie.fiche.model_dump(mode="json")
    en_ligne = centre.statut == StatutCentre.EN_LIGNE
    avant = _lisible({champ: getattr(centre, champ) for champ in fiche}) if en_ligne else {}
    lignes = [
        Ligne(
            nom=nom, valeur=valeur, avant=avant[nom] if avant.get(nom, valeur) != valeur else None
        )
        for nom, valeur in _lisible(fiche).items()
        if valeur or avant.get(nom)
    ]
    lignes.append(Ligne(nom="Vérifiée", valeur=MODES[saisie.mode]))
    return Apercu(f"/equipe/centre/{centre.id}", centre.modifie_le, lignes)


async def _rejouer(
    request: Request, session: AsyncSession, auteur: Principal, demande: DemandePublication
) -> None:
    from annuaire.routes.equipe import mettre_en_ligne

    saisie = Verification.model_validate(demande.corps)
    await mettre_en_ligne(session, auteur, demande.objet_id, saisie, demande.cree_le)


async def _brouillons(session: AsyncSession, _: Request) -> list[Brouillon]:
    demandes = select(DemandePublication.objet_id).where(DemandePublication.etat == EN_ATTENTE)
    centres = list(
        await session.scalars(
            select(Centre)
            .where(Centre.statut == StatutCentre.BROUILLON, Centre.id.not_in(demandes))
            .order_by(Centre.modifie_le)
            .limit(50)
        )
    )
    auteurs = await premiers_auteurs(session, JournalAudit, "centre", [c.id for c in centres])
    return [
        Brouillon(
            id=c.id,
            titre=c.nom,
            genre=GENRE,
            chemin=f"/equipe/centre/{c.id}",
            auteur_id=auteurs.get(c.id),
            modifie_le=c.modifie_le,
            reste="Appeler le centre, puis confirmer chaque point",
        )
        for c in centres
    ]


async def _files(session: AsyncSession, _: Request) -> list[File]:
    signales = await session.scalar(select(func.count(func.distinct(Signalement.centre_id)))) or 0
    return [File(nom="Fiches signalées par le public", nombre=signales, chemin="/equipe")]


ACCORDS = Accords(
    service="annuaire",
    modele=DemandePublication,
    audit=JournalAudit,
    gestes={"centre.verification": Geste(GENRE, "Fiche à mettre en ligne", _apercu, _rejouer)},
    brouillons=_brouillons,
    files=_files,
)
routeur = ACCORDS.routeur()
