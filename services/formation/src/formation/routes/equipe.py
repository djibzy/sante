"""L'équipe : promotions et inscriptions."""

import logging
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from formation import abonnements, acces, listes, passage, staffs
from formation.messager import Refus, annoncer, dans_le_groupe
from formation.models import (
    DeclarationPaiement,
    GenrePromotion,
    Inscription,
    JournalAudit,
    Promotion,
    StatutDeclaration,
    StatutInscription,
)
from formation.routes import EQUIPE, GESTION, adresse_ip, parametres
from formation.schemas import (
    AcceptationGroupee,
    DecisionInscription,
    InscriptionEquipe,
    ListeClasse,
    ModificationPromotion,
    NouvellePromotion,
    PromotionEquipe,
    ResultatRapprochement,
)
from socle.audit import journaliser
from socle.db import session_db
from socle.security import Principal

routeur = APIRouter(prefix="/api/v1/equipe", tags=["équipe"])
journal = logging.getLogger("formation.equipe")


@routeur.get("/promotions", summary="Toutes les promotions")
async def lister(
    _: Principal = Depends(EQUIPE), session: AsyncSession = Depends(session_db)
) -> list[PromotionEquipe]:
    promotions = list(await session.scalars(select(Promotion).order_by(Promotion.cree_le.desc())))
    lignes = await session.execute(
        select(Inscription.promotion_id, Inscription.statut, func.count()).group_by(
            Inscription.promotion_id, Inscription.statut
        )
    )
    nombres = {(promotion, statut): n for promotion, statut, n in lignes.all()}
    declarees = {
        promotion: n
        for promotion, n in (
            await session.execute(
                select(Inscription.promotion_id, func.count())
                .join(DeclarationPaiement, DeclarationPaiement.inscription_id == Inscription.id)
                .where(DeclarationPaiement.statut == StatutDeclaration.EN_ATTENTE)
                .group_by(Inscription.promotion_id)
            )
        ).all()
    }
    return [
        PromotionEquipe.model_validate(p).model_copy(
            update={
                "en_attente": nombres.get((p.id, StatutInscription.EN_ATTENTE), 0),
                "acceptes": nombres.get((p.id, StatutInscription.ACCEPTEE), 0),
                "declarations": declarees.get(p.id, 0),
            }
        )
        for p in promotions
    ]


@routeur.post(
    "/promotions", status_code=status.HTTP_201_CREATED, summary="Créer une promotion et son code"
)
async def creer(
    donnees: NouvellePromotion,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> PromotionEquipe:
    promotion = Promotion(
        **donnees.model_dump(),
        code=abonnements.nouveau_code(),
        est_ouverte=True,
    )
    session.add(promotion)
    await session.flush()
    journaliser(
        session,
        JournalAudit,
        action="promotion.creee",
        acteur_id=principal.id,
        objet_type="promotion",
        objet_id=promotion.id,
        adresse_ip=adresse_ip(request),
    )
    await session.commit()
    return PromotionEquipe.model_validate(promotion)


@routeur.patch("/promotions/{promotion_id}", summary="Corriger, ouvrir, archiver une promotion")
async def modifier(
    promotion_id: UUID,
    donnees: ModificationPromotion,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> PromotionEquipe:
    promotion = await acces.promotion(session, promotion_id)
    if promotion.genre == GenrePromotion.PACK:
        raise HTTPException(status.HTTP_409_CONFLICT, "Un pack se règle dans ses propres réglages")
    changements = donnees.model_dump(exclude_none=True)
    identite = changements.keys() & {"ecole", "filiere", "annee", "classe"}
    if identite and promotion.genre != GenrePromotion.CLASSE:
        raise HTTPException(status.HTTP_409_CONFLICT, "Un groupe de staffs garde son année")
    for champ, valeur in changements.items():
        if champ != "archivee":
            setattr(promotion, champ, valeur)
    if donnees.archivee is True:
        promotion.archivee_le = promotion.archivee_le or passage.maintenant()
    elif donnees.archivee is False and promotion.archivee_le is not None:
        promotion.archivee_le = None
        await session.flush()
        if promotion.abonnement_id is not None:  # ses places ont pu servir à une autre classe
            abonnement = await abonnements.verrouiller(session, promotion.abonnement_id)
            abonnements.exiger_places(abonnement, await abonnements.prises(session, abonnement.id))
    if promotion.archivee_le is not None:
        promotion.est_ouverte = False
    journaliser(
        session,
        JournalAudit,
        action="promotion.modifiee",
        acteur_id=principal.id,
        objet_type="promotion",
        objet_id=promotion.id,
        details={"champs": sorted(changements)},
        adresse_ip=adresse_ip(request),
    )
    await session.commit()
    return PromotionEquipe.model_validate(promotion)


@routeur.get("/promotions/{promotion_id}/inscriptions", summary="Étudiants d'une promotion")
async def inscriptions(
    promotion_id: UUID,
    _: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> list[InscriptionEquipe]:
    await acces.promotion(session, promotion_id)
    lignes = await session.scalars(
        select(Inscription)
        .where(Inscription.promotion_id == promotion_id)
        .order_by((Inscription.statut == StatutInscription.EN_ATTENTE).desc(), Inscription.numero)
    )
    return [InscriptionEquipe.model_validate(i) for i in lignes]


@routeur.post("/inscriptions/{inscription_id}/decision", summary="Accepter ou refuser un étudiant")
async def decider(
    inscription_id: UUID,
    decision: DecisionInscription,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> InscriptionEquipe:
    inscription = await session.scalar(
        select(Inscription)
        .options(selectinload(Inscription.promotion))
        .where(Inscription.id == inscription_id)
    )
    if inscription is None:
        raise acces.introuvable("Inscription")
    if decision.statut == StatutInscription.ACCEPTEE:
        await abonnements.verifier_place(session, inscription)
    acceptee = (
        decision.statut == StatutInscription.ACCEPTEE and inscription.statut != decision.statut
    )
    sortie = (
        decision.statut == StatutInscription.REFUSEE
        and inscription.statut == StatutInscription.ACCEPTEE
    )
    _trancher(session, request, principal, inscription, decision.statut)
    await session.commit()
    reglages = parametres(request)
    if acceptee:
        await _souhaiter_la_bienvenue(request, inscription.promotion, [inscription.compte_id])
    groupe = await staffs.groupe_de(session, inscription.promotion_id) if sortie else None
    if groupe is not None:
        try:
            compte = str(inscription.compte_id)
            await dans_le_groupe(reglages, groupe.id, "exclure", compte_id=compte)
        except (httpx.HTTPError, Refus) as exc:  # l'accès est fermé ; il reste à sortir à la main
            journal.warning("Sortie du groupe non faite : %s", type(exc).__name__)
    return InscriptionEquipe.model_validate(inscription)


def _trancher(
    session: AsyncSession,
    request: Request,
    principal: Principal,
    inscription: Inscription,
    statut: StatutInscription,
) -> None:
    inscription.statut = statut
    journaliser(
        session,
        JournalAudit,
        action="inscription.decidee",
        acteur_id=principal.id,
        objet_type="inscription",
        objet_id=inscription.id,
        details={"statut": statut},
        adresse_ip=adresse_ip(request),
    )


async def _souhaiter_la_bienvenue(
    request: Request, promotion: Promotion, comptes: list[UUID]
) -> None:
    reglages = parametres(request)
    texte = f"Votre inscription est acceptée : votre espace est ouvert. {reglages.url_publique}"
    if promotion.lien_telegram:
        texte += f"\n\nLe groupe Telegram : {promotion.lien_telegram}"
    await annoncer(reglages, comptes, texte.strip())


async def _demandes(session: AsyncSession, promotion_id: UUID) -> list[Inscription]:
    promotion = await acces.promotion(session, promotion_id)
    if promotion.genre != GenrePromotion.CLASSE:
        raise HTTPException(status.HTTP_409_CONFLICT, "Seule une classe a une liste d'élèves")
    return list(
        await session.scalars(
            select(Inscription)
            .options(selectinload(Inscription.promotion))
            .where(
                Inscription.promotion_id == promotion_id,
                Inscription.statut == StatutInscription.EN_ATTENTE,
            )
            .order_by(Inscription.numero)
            .with_for_update(of=Inscription)
        )
    )


@routeur.post(
    "/promotions/{promotion_id}/rapprochement",
    summary="Comparer les demandes à la liste de la classe (rien n'est enregistré)",
)
async def rapprocher(
    promotion_id: UUID,
    liste: ListeClasse,
    _: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> ResultatRapprochement:
    return listes.rapprocher(await _demandes(session, promotion_id), liste.noms)


@routeur.post("/promotions/{promotion_id}/acceptation", summary="Accepter plusieurs étudiants")
async def accepter_ensemble(
    promotion_id: UUID,
    demande: AcceptationGroupee,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> list[InscriptionEquipe]:
    """Toutes ou aucune : s'il manque des places, rien ne change."""
    voulues = set(demande.inscriptions)
    retenues = [i for i in await _demandes(session, promotion_id) if i.id in voulues]
    if len(retenues) != len(voulues):
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Une demande a déjà été traitée : rechargez la page"
        )
    for inscription in retenues:
        await abonnements.verifier_place(session, inscription)
        _trancher(session, request, principal, inscription, StatutInscription.ACCEPTEE)
        await session.flush()
    await session.commit()
    await _souhaiter_la_bienvenue(request, retenues[0].promotion, [i.compte_id for i in retenues])
    return [InscriptionEquipe.model_validate(i) for i in retenues]
