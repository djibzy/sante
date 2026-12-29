"""Ce que Professionnels montre à la direction : les annonces à approuver, et ce qui attend
l'équipe. Voir `socle.publication`. Un diplôme n'y paraît qu'en nombre."""

from datetime import date
from typing import Any

from fastapi import Request
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from professionnels.models import (
    Annonce,
    Changement,
    DemandePublication,
    JournalAudit,
    Message,
    Profil,
    StatutAnnonce,
    StatutProfil,
    TypeAnnonce,
)
from professionnels.schemas import SaisieAnnonce, SaisieMiseEnAvant
from socle.publication import EN_ATTENTE, Accords, Apercu, File, Geste, Ligne
from socle.security import Principal

GENRE = "professionnels:annonce"
CHAMPS = {
    "titre": "Titre", "structure": "Structure", "lieu": "Lieu", "ville": "Ville",
    "description": "Description", "contact": "Contact", "contrat": "Contrat", "theme": "Thème",
    "metiers": "Métiers visés", "cout_fcfa": "Coût (FCFA)", "debut_le": "Début", "fin_le": "Fin",
    "date_limite": "Dernier jour pour répondre", "lien": "Lien", "en_ligne": "À distance",
    "publique": "Dans le catalogue public", "inscriptions_ouvertes": "Inscriptions ouvertes",
    "inscription_ici": "Inscription sur le site",
}  # fmt: skip


def _lisible(valeur: Any) -> str:
    if isinstance(valeur, bool):
        return "Oui" if valeur else "Non"
    if isinstance(valeur, date):
        return f"{valeur:%d/%m/%Y}"
    if isinstance(valeur, list):
        return ", ".join(str(v) for v in valeur)
    return "" if valeur is None else str(valeur)


async def _apercu(session: AsyncSession, demande: DemandePublication) -> Apercu | None:
    annonce = await session.get(Annonce, demande.objet_id)
    if annonce is None:
        return None
    chemin = "/equipe/annonces"
    if demande.geste == "annonce.mise_en_avant":
        jusqu_au = SaisieMiseEnAvant.model_validate(demande.corps).jusqu_au
        fin = _lisible(jusqu_au) or "Ne plus la mettre en avant"
        return Apercu(chemin, annonce.modifie_le, [Ligne(nom="En tête jusqu'au", valeur=fin)])
    saisie: Any = annonce
    if demande.geste == "annonce.correction":
        saisie = SaisieAnnonce.model_validate(demande.corps)
    emploi = annonce.type == TypeAnnonce.EMPLOI
    lignes = [Ligne(nom="Type", valeur="Offre d'emploi" if emploi else "Formation")]
    for champ, nom in CHAMPS.items():
        valeur, avant = _lisible(getattr(saisie, champ)), _lisible(getattr(annonce, champ))
        if valeur != avant or valeur not in ("", "Non"):
            lignes.append(Ligne(nom=nom, valeur=valeur, avant=avant if valeur != avant else None))
    return Apercu(chemin, annonce.modifie_le, lignes)


async def _publier(
    request: Request, session: AsyncSession, auteur: Principal, demande: DemandePublication
) -> None:
    from professionnels.routes.annonces import publier

    await publier(demande.objet_id, request, auteur, session)


async def _corriger(
    request: Request, session: AsyncSession, auteur: Principal, demande: DemandePublication
) -> None:
    from professionnels.routes.annonces import corriger

    saisie = SaisieAnnonce.model_validate(demande.corps)
    await corriger(demande.objet_id, saisie, request, auteur, session)


async def _mettre_en_avant(
    request: Request, session: AsyncSession, auteur: Principal, demande: DemandePublication
) -> None:
    from professionnels.routes.annonces import mettre_en_avant

    saisie = SaisieMiseEnAvant.model_validate(demande.corps)
    await mettre_en_avant(demande.objet_id, saisie, request, auteur, session)


async def _files(session: AsyncSession, _: Request) -> list[File]:
    async def compter(*conditions: Any) -> int:
        return await session.scalar(select(func.count()).where(*conditions)) or 0

    demandees = select(DemandePublication.objet_id).where(DemandePublication.etat == EN_ATTENTE)
    diplomes = await compter(Profil.statut == StatutProfil.EN_ATTENTE) + await compter(
        Changement.statut == StatutProfil.EN_ATTENTE
    )
    proposees = await compter(
        Annonce.statut == StatutAnnonce.PROPOSEE, Annonce.id.not_in(demandees)
    )
    signales = await compter(Message.signale.is_(True))
    return [
        File(nom="Diplômes à vérifier", nombre=diplomes, chemin="/equipe"),
        File(nom="Annonces proposées, à relire", nombre=proposees, chemin="/equipe/annonces"),
        File(nom="Messages signalés dans le canal", nombre=signales, chemin="/equipe/canal"),
    ]


ACCORDS = Accords(
    service="professionnels",
    modele=DemandePublication,
    audit=JournalAudit,
    gestes={
        "annonce.publication": Geste(GENRE, "Annonce à mettre en ligne", _apercu, _publier),
        "annonce.correction": Geste(GENRE, "Correction d'une annonce en ligne", _apercu, _corriger),
        "annonce.mise_en_avant": Geste(
            GENRE, "Annonce à mettre en avant", _apercu, _mettre_en_avant
        ),
    },
    files=_files,
)
routeur = ACCORDS.routeur()
