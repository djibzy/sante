"""Le client : panier chiffré, commande (avec ou sans compte), suivi, annulation."""

from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from marche import commandes
from marche.messager import ecrire
from marche.models import Commande, JournalAudit, StatutCommande
from marche.routes import adresse_ip, introuvable, parametres
from marche.schemas import (
    CommandeVue,
    NoteDonnee,
    NouvelleCommande,
    PanierChiffre,
    PanierDemande,
)
from marche.vues import vue_commande
from socle.audit import journaliser
from socle.db import session_db
from socle.limites import LimiteDebit, LimiteParCompte
from socle.security import Principal, principal_optionnel, principal_requis

routeur = APIRouter(prefix="/api/v1", tags=["commandes"])
COMMANDES = LimiteParCompte("commande", 20, 3600)
SUIVI = LimiteDebit("suivi", 120, 60)


@routeur.post("/panier", summary="Prix, frais et disponibilité du panier")
async def panier(
    demande: PanierDemande, session: AsyncSession = Depends(session_db)
) -> PanierChiffre:
    return (await commandes.chiffrer(session, demande))[0]


@routeur.post(
    "/commandes",
    status_code=status.HTTP_201_CREATED,
    summary="Commander ; le même envoi répété rend la même commande",
    dependencies=[Depends(COMMANDES)],
)
async def commander(
    demande: NouvelleCommande,
    request: Request,
    taches: BackgroundTasks,
    principal: Principal | None = Depends(principal_optionnel),
    session: AsyncSession = Depends(session_db),
) -> CommandeVue:
    if deja := await commandes.par_cle(session, demande.cle):
        return vue_commande(deja)
    commande = await commandes.passer(session, demande, principal.id if principal else None)
    await session.flush()
    journaliser(
        session,
        JournalAudit,
        action="commande.passee",
        acteur_id=commande.compte_id,
        objet_type="commande",
        objet_id=commande.id,
        details={"boutiques": len(commande.parts)},
        adresse_ip=adresse_ip(request),
    )
    await session.commit()
    enregistree = await commandes.par_cle(session, demande.cle)
    assert enregistree is not None
    p = parametres(request)
    for part in enregistree.parts:
        texte = (
            f"Nouvelle commande {enregistree.reference} pour {part.boutique.nom}. "
            f"À préparer : {p.url_publique}/vendeur"
        )
        sms = f"Le marche Yasal : nouvelle commande a preparer. {p.url_publique}/vendeur"
        taches.add_task(ecrire, p, part.boutique.proprietaire_id, texte, sms)
    return vue_commande(enregistree)


@routeur.get("/mes-commandes", summary="Commandes du compte connecté")
async def les_miennes(
    principal: Principal = Depends(principal_requis), session: AsyncSession = Depends(session_db)
) -> list[CommandeVue]:
    lignes = await session.scalars(
        select(Commande)
        .options(*commandes.PARTS)
        .where(Commande.compte_id == principal.id)
        .order_by(Commande.cree_le.desc())
        .limit(100)
    )
    return [vue_commande(c) for c in lignes]


async def _suivie(
    session: AsyncSession, reference: str, cle: str, principal: Principal | None
) -> Commande:
    """Par la clé gardée sur le téléphone, ou par le compte qui a commandé. Sinon « introuvable » :
    rien ne dit que la référence existe."""
    commande = await session.scalar(
        select(Commande)
        .options(*commandes.PARTS)
        .where(Commande.reference == reference.upper())
        .execution_options(populate_existing=True)
    )
    if commande is not None and (
        (cle and commande.cle_empreinte == commandes.empreinte(cle))
        or (principal is not None and commande.compte_id == principal.id)
    ):
        return commande
    raise introuvable("Commande")


@routeur.get("/commandes/{reference}", summary="Suivi", dependencies=[Depends(SUIVI)])
async def suivre(
    reference: str,
    x_cle_suivi: str = Header(default=""),
    principal: Principal | None = Depends(principal_optionnel),
    session: AsyncSession = Depends(session_db),
) -> CommandeVue:
    return vue_commande(await _suivie(session, reference, x_cle_suivi, principal))


@routeur.post(
    "/commandes/{reference}/parts/{part_id}/annulation",
    summary="Annuler auprès d'une boutique, tant qu'elle n'a rien préparé",
    dependencies=[Depends(SUIVI)],
)
async def annuler(
    reference: str,
    part_id: UUID,
    request: Request,
    taches: BackgroundTasks,
    x_cle_suivi: str = Header(default=""),
    principal: Principal | None = Depends(principal_optionnel),
    session: AsyncSession = Depends(session_db),
) -> CommandeVue:
    commande = await _suivie(session, reference, x_cle_suivi, principal)
    if part_id not in {p.id for p in commande.parts}:
        raise introuvable("Commande")
    part = await commandes.part_verrouillee(session, part_id)
    assert part is not None
    if part.statut != StatutCommande.RECUE:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "La boutique a déjà préparé la commande : appelez-la"
        )
    await commandes.avancer(session, part, StatutCommande.ANNULEE, commandes.ANNULEE_PAR_LE_CLIENT)
    journaliser(
        session,
        JournalAudit,
        action="commande.annulee_par_le_client",
        acteur_id=principal.id if principal else None,
        objet_type="sous_commande",
        objet_id=part.id,
        adresse_ip=adresse_ip(request),
    )
    await session.commit()
    texte = f"Commande {commande.reference} annulée par le client : ne la préparez pas."
    sms = f"Le marche Yasal : commande {commande.reference} annulee par le client."
    taches.add_task(ecrire, parametres(request), part.boutique.proprietaire_id, texte, sms)
    return vue_commande(await _suivie(session, reference, x_cle_suivi, principal))


@routeur.post(
    "/commandes/{reference}/parts/{part_id}/note",
    summary="Noter la boutique, une fois servi",
    dependencies=[Depends(SUIVI)],
)
async def noter(
    reference: str,
    part_id: UUID,
    avis: NoteDonnee,
    x_cle_suivi: str = Header(default=""),
    principal: Principal | None = Depends(principal_optionnel),
    session: AsyncSession = Depends(session_db),
) -> CommandeVue:
    commande = await _suivie(session, reference, x_cle_suivi, principal)
    if part_id not in {p.id for p in commande.parts}:
        raise introuvable("Commande")
    part = await commandes.part_verrouillee(session, part_id)
    assert part is not None
    if (
        part.boutique.proprietaire_id
        and principal
        and (part.boutique.proprietaire_id == principal.id)
    ):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Vous ne pouvez pas noter votre boutique")
    await commandes.noter(session, part, avis.note)
    await session.commit()
    return vue_commande(await _suivie(session, reference, x_cle_suivi, principal))
