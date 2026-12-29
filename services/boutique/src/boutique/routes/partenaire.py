"""Espace du partenaire (atelier de couture, imprimeur) : les commandes que la gestion lui a
confiées, et rien d'autre. Ni téléphone, ni adresse, ni montant du client : ce qu'il faut pour
fabriquer (articles, tailles, texte et logo à broder, date promise). Il fait avancer les pièces
comme l'atelier, et la gestion voit où en est le travail.
"""

from datetime import date
from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel
from sqlalchemy import Select, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from boutique import broderie, logos, papeterie
from boutique.atelier.schemas import ChangementEtat, OrdreVue
from boutique.commandes import acces
from boutique.commandes.cycle import FINIES, LIBELLES, Statut
from boutique.commandes.epreuve import reponse_epreuve
from boutique.config import ROLE_PARTENAIRE, ParametresBoutique
from boutique.creations import Creation
from boutique.models import Commande, MembreEquipe, OrdreFabrication
from boutique.papeterie import EnTete
from boutique.routes import atelier
from socle.db import session_db
from socle.security import Principal, exiger_role

routeur = APIRouter(prefix="/api/v1/partenaire", tags=["partenaire"])
partenaire = exiger_role(ROLE_PARTENAIRE)
INTROUVABLE = "Cette commande ne vous est pas confiée"


class LignePartenaire(BaseModel):
    id: UUID
    libelle: str
    quantite: int
    personnalisation: str | None
    finition: str | None = None  # « fil doré, écriture cursive »
    logo: str | None  # emplacement (« dos »), image : …/lignes/{id}/logo
    # Papeterie : ce qu'il faut imprimer. Les coordonnées de l'en-tête sont celles que le client
    # veut voir imprimées, pas celles qui servent à le joindre.
    en_tete: EnTete | None = None
    numero_debut: int | None = None
    numero_fin: int | None = None
    creation: Creation | None = None  # le dessin à reproduire


class CommandePartenaire(BaseModel):
    reference: str
    client: str
    statut_libelle: str
    date_promise: date | None
    lignes: list[LignePartenaire]
    ordres: list[OrdreVue]
    bon_a_tirer: bool = (
        False  # papeterie : épreuve validée, à imprimer telle quelle (…/epreuve.pdf)
    )


async def _membre(session: AsyncSession, principal: Principal) -> MembreEquipe:
    membre = await session.scalar(
        select(MembreEquipe).where(
            MembreEquipe.compte_id == principal.id, MembreEquipe.est_actif.is_(True)
        )
    )
    if membre is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Votre accès de partenaire est fermé")
    return membre


def _confiees(membre: MembreEquipe) -> Select[Commande]:
    return (
        select(Commande)
        .options(selectinload(Commande.lignes))
        .where(Commande.confiee_a_id == membre.id, Commande.statut.not_in(FINIES))
    )


async def _commande(session: AsyncSession, membre: MembreEquipe, reference: str) -> Commande:
    commande = await session.scalar(
        _confiees(membre).where(Commande.numero == acces.numero(reference))
    )
    if commande is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, INTROUVABLE)
    return commande


@routeur.get("/commandes", summary="Les commandes qui me sont confiées")
async def mes_commandes(
    principal: Principal = Depends(partenaire), session: AsyncSession = Depends(session_db)
) -> list[CommandePartenaire]:
    membre = await _membre(session, principal)
    commandes = list(
        await session.scalars(
            _confiees(membre).order_by(Commande.date_promise.asc().nulls_last(), Commande.numero)
        )
    )
    ordres: dict[UUID, list[OrdreVue]] = {c.id: [] for c in commandes}
    for ordre_id, commande_id in await session.execute(
        select(OrdreFabrication.id, OrdreFabrication.commande_id)
        .where(OrdreFabrication.commande_id.in_(ordres))
        .order_by(OrdreFabrication.cree_le)
    ):
        ordres[commande_id].append(await atelier.vue_de(session, ordre_id))
    return [
        CommandePartenaire(
            reference=c.reference,
            client=c.etablissement or c.nom_client,
            statut_libelle=LIBELLES[Statut(c.statut)],
            date_promise=c.date_promise,
            bon_a_tirer=papeterie.empreinte(c.lignes) is not None and papeterie.epreuve_validee(c),
            lignes=[
                LignePartenaire(
                    id=ligne.id,
                    libelle=ligne.libelle,
                    quantite=ligne.quantite,
                    personnalisation=ligne.personnalisation,
                    finition=broderie.finition(ligne.fil, ligne.ecriture),
                    logo=logos.libelle(ligne.emplacement_logo) if ligne.logo else None,
                    en_tete=EnTete.model_validate(ligne.en_tete) if ligne.en_tete else None,
                    numero_debut=ligne.numero_debut,
                    numero_fin=ligne.numero_fin,
                    creation=Creation.model_validate(ligne.creation) if ligne.creation else None,
                )
                for ligne in c.lignes
            ],
            ordres=ordres[c.id],
        )
        for c in commandes
    ]


@routeur.get(
    "/commandes/{reference}/epreuve.pdf",
    summary="Papeterie : le bon à tirer validé par le client",
)
async def bon_a_tirer(
    reference: str,
    principal: Principal = Depends(partenaire),
    session: AsyncSession = Depends(session_db),
) -> Response:
    commande = await _commande(session, await _membre(session, principal), reference)
    if not papeterie.epreuve_validee(commande):
        raise HTTPException(status.HTTP_409_CONFLICT, "L'épreuve n'est pas encore validée")
    return reponse_epreuve(commande)


@routeur.get(
    "/commandes/{reference}/lignes/{ligne_id}/logo",
    summary="Logo du client à broder ou imprimer",
    response_class=FileResponse,
)
async def logo(
    reference: str,
    ligne_id: UUID,
    request: Request,
    principal: Principal = Depends(partenaire),
    session: AsyncSession = Depends(session_db),
) -> FileResponse:
    commande = await _commande(session, await _membre(session, principal), reference)
    ligne = next((ligne for ligne in commande.lignes if ligne.id == ligne_id), None)
    parametres: ParametresBoutique = request.app.state.parametres
    fichier = logos.chemin(Path(parametres.dossier_medias), ligne.logo if ligne else None)
    if fichier is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Pas de logo pour cet article")
    return FileResponse(
        fichier,
        media_type="image/webp",
        headers={"Cache-Control": "private, max-age=3600", "X-Robots-Tag": "noindex"},
    )


@routeur.post("/ordres/{ordre_id}/etat", summary="Faire avancer une pièce qui m'est confiée")
async def avancer(
    ordre_id: UUID,
    donnees: ChangementEtat,
    principal: Principal = Depends(partenaire),
    session: AsyncSession = Depends(session_db),
) -> OrdreVue:
    membre = await _membre(session, principal)
    ordre = await session.scalar(
        select(OrdreFabrication)
        .join(Commande, Commande.id == OrdreFabrication.commande_id)
        .where(OrdreFabrication.id == ordre_id, Commande.confiee_a_id == membre.id)
    )
    if ordre is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Cette pièce ne vous est pas confiée")
    await atelier.avancer(session, ordre, donnees, principal.id)
    await session.commit()
    return await atelier.vue_de(session, ordre_id)
