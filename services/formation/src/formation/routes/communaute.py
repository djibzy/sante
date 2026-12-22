"""L'équipe ouvre les groupes de staffs, un par année, et leur relie un groupe Telegram."""

from datetime import timedelta
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from formation import abonnements, acces, passage, staffs
from formation.messager import Refus, dans_le_groupe, etat_du_groupe, le_bot, regle
from formation.models import (
    CodeGroupe,
    GenrePromotion,
    Groupe,
    Inscription,
    JournalAudit,
    Promotion,
    StatutInscription,
)
from formation.routes import GESTION, adresse_ip, parametres
from formation.schemas import (
    CommunauteEquipe,
    DemandeLiaisonGroupe,
    EtatGroupeVue,
    GroupeVue,
    LiaisonGroupe,
    NouveauGroupeStaffs,
    PromotionEquipe,
)
from socle.audit import journaliser
from socle.db import session_db
from socle.security import Principal

routeur = APIRouter(prefix="/api/v1/equipe", tags=["communauté"])
MINUTES = 60
ANNEES = {1: "1re année", 2: "2e année", 3: "3e année"}
INVITATION = (
    "Étudiants en santé, les staffs sont ouverts !\n\n"
    "Chaque semaine, un étudiant présente un sujet en 5 minutes. Vous posez vos questions, vous "
    "faites l'exercice, et on corrige ensemble. Toutes les écoles sont les bienvenues : un groupe "
    "par année.\n\n"
    "Vous pouvez aussi proposer votre sujet."
)


def _telegram_injoignable() -> HTTPException:
    return HTTPException(
        status.HTTP_503_SERVICE_UNAVAILABLE, "Telegram ne répond pas : réessayez dans un instant"
    )


@routeur.get("/communaute", summary="Les groupes de staffs et leurs groupes Telegram")
async def lire(
    request: Request,
    _: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> CommunauteEquipe:
    promotions = await session.scalars(
        select(Promotion)
        .where(Promotion.genre == GenrePromotion.COMMUNAUTE)
        .order_by(Promotion.annee)
    )
    lignes = await session.execute(
        select(Inscription.promotion_id, Inscription.statut, func.count()).group_by(
            Inscription.promotion_id, Inscription.statut
        )
    )
    nombres = {(p, s): n for p, s, n in lignes.all()}
    groupes = await session.scalars(select(Groupe).order_by(Groupe.relie_le))
    try:
        bot = (await le_bot(parametres(request)))["nom"]
    except (httpx.HTTPError, Refus):
        bot = ""  # l'écran reste utile sans ce lien
    return CommunauteEquipe(
        telegram_regle=regle(parametres(request)),
        lien_invitation=f"https://t.me/{bot}?start=staffs" if bot else "",
        promotions=[
            PromotionEquipe.model_validate(p).model_copy(
                update={
                    "en_attente": nombres.get((p.id, StatutInscription.EN_ATTENTE), 0),
                    "acceptes": nombres.get((p.id, StatutInscription.ACCEPTEE), 0),
                }
            )
            for p in promotions
        ],
        groupes=[GroupeVue.model_validate(g) for g in groupes],
    )


@routeur.post(
    "/communaute", status_code=status.HTTP_201_CREATED, summary="Ouvrir les staffs d'une année"
)
async def ouvrir(
    demande: NouveauGroupeStaffs,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> PromotionEquipe:
    deja = await session.scalar(
        select(Promotion.id).where(
            Promotion.genre == GenrePromotion.COMMUNAUTE, Promotion.annee == demande.annee
        )
    )
    if deja is not None:
        raise staffs.refus("Les staffs de cette année sont déjà ouverts")
    promotion = Promotion(
        genre=GenrePromotion.COMMUNAUTE,
        ecole="Toutes les écoles",
        filiere="Toutes les filières",
        annee=demande.annee,
        titre=f"Staffs, {ANNEES[demande.annee]}",
        code=abonnements.nouveau_code(),
        est_ouverte=True,
    )
    session.add(promotion)
    await session.flush()
    journaliser(
        session,
        JournalAudit,
        action="communaute.ouverte",
        acteur_id=principal.id,
        objet_type="promotion",
        objet_id=promotion.id,
        adresse_ip=adresse_ip(request),
    )
    await session.commit()
    return PromotionEquipe.model_validate(promotion)


@routeur.post("/groupes/liaison", summary="Le lien qui ajoute le bot au groupe et le relie")
async def relier(
    demande: DemandeLiaisonGroupe,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> LiaisonGroupe:
    if demande.promotion_id is not None:
        promotion = await acces.promotion(session, demande.promotion_id)
        if promotion.genre == GenrePromotion.PACK:
            raise staffs.refus("Un pack n'a pas de groupe")
    try:
        bot = await le_bot(parametres(request))
    except (httpx.HTTPError, Refus):
        raise _telegram_injoignable() from None
    if not bot["nom"]:
        raise staffs.refus("Le bot Telegram n'est pas encore réglé sur le serveur")
    code = abonnements.nouveau_code(16)
    session.add(
        CodeGroupe(
            code=code,
            promotion_id=demande.promotion_id,
            expire_le=passage.maintenant() + timedelta(minutes=MINUTES),
        )
    )
    journaliser(
        session,
        JournalAudit,
        action="groupe.code_demande",
        acteur_id=principal.id,
        objet_type="promotion",
        objet_id=demande.promotion_id,
        adresse_ip=adresse_ip(request),
    )
    await session.commit()
    # À l'entrée de la communauté, le bot n'annonce que : aucun pouvoir sur les membres.
    droits = bot["droits"] if demande.promotion_id else "pin_messages"
    return LiaisonGroupe(
        lien=f"https://t.me/{bot['nom']}?startgroup={code}&admin={droits}",
        commande=f"/start@{bot['nom']} {code}",
        minutes=MINUTES,
    )


async def _groupe(session: AsyncSession, identifiant: UUID) -> Groupe:
    groupe = await session.get(Groupe, identifiant)
    if groupe is None:
        raise acces.introuvable("Groupe")
    return groupe


@routeur.get("/groupes/{groupe_id}/etat", summary="Le bot peut-il tenir ce groupe ?")
async def etat(
    groupe_id: UUID,
    request: Request,
    _: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> EtatGroupeVue:
    await _groupe(session, groupe_id)
    try:
        vu = await etat_du_groupe(parametres(request), groupe_id)
    except (httpx.HTTPError, Refus):
        return EtatGroupeVue(joignable=False)
    return EtatGroupeVue(
        joignable=True,
        administrateur=vu["administrateur"],
        manquants=vu["manquants"],
        membres=vu["membres"],
    )


@routeur.post("/groupes/{groupe_id}/lien", summary="Créer le lien d'entrée, filtré par le bot")
async def lien_d_entree(
    groupe_id: UUID,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> PromotionEquipe:
    """Qui touche ce lien demande à entrer ; le bot n'accepte que les étudiants déjà acceptés."""
    groupe = await _groupe(session, groupe_id)
    if groupe.promotion_id is None:
        raise staffs.refus("L'entrée de la communauté garde son propre lien")
    promotion = await acces.promotion(session, groupe.promotion_id)
    try:
        bilan = await dans_le_groupe(parametres(request), groupe_id, "lien")
    except Refus:
        raise staffs.refus(
            "Le bot ne peut pas créer de lien : dans le groupe, donnez-lui le droit d'inviter"
        ) from None
    except httpx.HTTPError:
        raise _telegram_injoignable() from None
    promotion.lien_telegram = bilan["lien"]
    journaliser(
        session,
        JournalAudit,
        action="groupe.lien_cree",
        acteur_id=principal.id,
        objet_type="groupe",
        objet_id=groupe_id,
        adresse_ip=adresse_ip(request),
    )
    await session.commit()
    return PromotionEquipe.model_validate(promotion)


@routeur.post(
    "/groupes/{groupe_id}/invitation",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Publier l'invitation aux staffs dans ce groupe",
)
async def inviter(
    groupe_id: UUID,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> None:
    await _groupe(session, groupe_id)
    bouton = {"texte": "Rejoindre les staffs", "commencer": "staffs"}
    try:
        await dans_le_groupe(
            parametres(request), groupe_id, "message",
            texte=INVITATION, boutons=[[bouton]], epingler=True,
        )  # fmt: skip
    except Refus:
        raise staffs.refus(
            "Le bot ne peut pas écrire ici : vérifiez qu'il est dans le groupe"
        ) from None
    except httpx.HTTPError:
        raise _telegram_injoignable() from None
    journaliser(
        session,
        JournalAudit,
        action="groupe.invitation",
        acteur_id=principal.id,
        objet_type="groupe",
        objet_id=groupe_id,
        adresse_ip=adresse_ip(request),
    )
    await session.commit()


@routeur.delete(
    "/groupes/{groupe_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Ne plus tenir ce groupe",
)
async def delier(
    groupe_id: UUID,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> None:
    await session.delete(await _groupe(session, groupe_id))
    journaliser(
        session,
        JournalAudit,
        action="groupe.delie",
        acteur_id=principal.id,
        objet_type="groupe",
        objet_id=groupe_id,
        adresse_ip=adresse_ip(request),
    )
    await session.commit()
