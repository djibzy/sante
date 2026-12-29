"""Droits des personnes (loi n° 2013-015) : télécharger ses données, supprimer son compte.

La suppression anonymise le compte (le numéro redevient libre) et coupe ses sessions. Chaque
produit oublie de son côté ce qui le concerne, et doit le faire AVANT la suppression du compte :
une fois le compte supprimé, la personne ne peut plus se reconnecter pour recommencer si un
produit n'a pas été joint. L'interface vérifie donc d'abord le mot de passe
(`/suppression/verification`), fait effacer chaque produit, puis supprime le compte. Si ce
dernier appel échoue, le compte reste, sans données dans les produits : la personne recommence.
"""

import asyncio
import secrets
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import delete, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from comptes import annuaire, numero
from comptes.models import (
    AccesTelegram,
    Adhesion,
    CodeVerification,
    Consentement,
    Conversation,
    JetonRafraichissement,
    JournalAudit,
    LiaisonTelegram,
    MessageSms,
    MessageTelegram,
    MessageVisiteur,
    Organisation,
    TacheEquipe,
    Utilisateur,
)
from comptes.routes.auth import (
    CHEMIN_COOKIE,
    NOM_COOKIE,
    _hacheur,
    _ip,
    _mot_de_passe_valide,
    _parametres,
)
from socle.audit import journaliser
from socle.db import session_db
from socle.limites import LimiteDebit
from socle.security import Principal, principal_requis

routeur = APIRouter(prefix="/api/v1/auth", tags=["mes données"])
NOM_SUPPRIME = "Compte supprimé"


class Suppression(BaseModel):
    mot_de_passe: str = Field(min_length=1, max_length=128)


async def _compte(session: AsyncSession, principal: Principal) -> Utilisateur:
    utilisateur = await session.get(Utilisateur, principal.id, with_for_update=True)
    if utilisateur is None or not utilisateur.est_actif:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Compte introuvable")
    return utilisateur


@routeur.get("/mes-donnees", summary="Toutes mes données du service Comptes")
async def mes_donnees(
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    u = await _compte(session, principal)
    consentements = await session.scalars(
        select(Consentement).where(Consentement.utilisateur_id == u.id)
    )
    organisations = await session.execute(
        select(Organisation.nom, Organisation.type, Adhesion.role, Adhesion.cree_le)
        .join(Adhesion, Adhesion.organisation_id == Organisation.id)
        .where(Adhesion.utilisateur_id == u.id)
    )
    sessions = await session.scalars(
        select(JetonRafraichissement).where(
            JetonRafraichissement.utilisateur_id == u.id,
            JetonRafraichissement.revoque_le.is_(None),
        )
    )
    liaison = await session.scalar(
        select(LiaisonTelegram).where(LiaisonTelegram.utilisateur_id == u.id)
    )
    messages = await session.scalars(
        select(MessageTelegram)
        .where(MessageTelegram.utilisateur_id == u.id)
        .order_by(MessageTelegram.cree_le)
    )
    sms = await session.scalars(
        select(MessageSms).where(MessageSms.utilisateur_id == u.id).order_by(MessageSms.cree_le)
    )
    ecrits = await session.scalars(
        select(MessageVisiteur)
        .join(Conversation, Conversation.id == MessageVisiteur.conversation_id)
        .where(Conversation.utilisateur_id == u.id)
        .order_by(MessageVisiteur.cree_le)
    )
    taches = await session.scalars(
        select(TacheEquipe).where(TacheEquipe.compte_id == u.id).order_by(TacheEquipe.cree_le)
    )
    journal = await session.scalars(
        select(JournalAudit)
        .where(or_(JournalAudit.acteur_id == u.id, JournalAudit.objet_id == str(u.id)))
        .order_by(JournalAudit.cree_le)
    )
    return {
        "service": "comptes",
        "exporte_le": datetime.now(UTC).isoformat(),
        "compte": {
            "id": str(u.id),
            "nom": u.nom,
            "telephone": u.telephone,
            "langue": u.langue,
            "roles": u.roles,
            "publie_sans_accord": u.publications,
            "cree_le": u.cree_le.isoformat(),
            "derniere_connexion": u.derniere_connexion.isoformat()
            if u.derniere_connexion
            else None,
            # Le secret partagé avec l'application d'authentification n'est jamais exporté.
            "telephone_verifie_le": u.telephone_verifie_le.isoformat()
            if u.telephone_verifie_le
            else None,
            "second_facteur_actif_le": u.second_facteur_actif_le.isoformat()
            if u.second_facteur_actif_le
            else None,
        },
        "consentements": [
            {
                "objet": c.objet,
                "version": c.version,
                "accepte_le": c.accepte_le.isoformat(),
                "retire_le": c.retire_le.isoformat() if c.retire_le else None,
            }
            for c in consentements
        ],
        "organisations": [
            {"nom": nom, "type": type_, "role": role, "depuis": depuis.isoformat()}
            for nom, type_, role, depuis in organisations
        ],
        # Le numéro de la conversation n'a de sens que pour Telegram : le nom suffit.
        "telegram": {
            "nom_telegram": liaison.nom_telegram,
            "telephone": liaison.telephone,
            "relie_le": liaison.relie_le.isoformat(),
        }
        if liaison
        else None,
        # Rappels et annonces envoyés par le bot ces 7 derniers jours.
        "messages_telegram": [
            {
                "source": m.source,
                "texte": m.texte,
                "le": m.cree_le.isoformat(),
                "envoye": m.envoye_le is not None,
            }
            for m in messages
        ],
        # Rappels reçus par SMS (comptes sans Telegram) ces 7 derniers jours.
        "rappels_sms": [
            {
                "source": m.source,
                "texte": m.texte,
                "le": m.cree_le.isoformat(),
                "envoye": m.envoye_le is not None,
            }
            for m in sms
        ],
        # « Écrire à l'équipe », avec ce compte.
        "messages_avec_l_equipe": [
            {"de_l_equipe": m.equipe, "texte": m.texte, "le": m.cree_le.isoformat()} for m in ecrits
        ],
        # Ce que la direction lui a confié.
        "taches": [
            {
                "titre": t.titre,
                "details": t.details,
                "echeance": t.echeance.isoformat() if t.echeance else None,
                "fait_le": t.fait_le.isoformat() if t.fait_le else None,
            }
            for t in taches
        ],
        "sessions_ouvertes": [
            {
                "appareil": s.appareil,
                "ouverte_le": s.cree_le.isoformat(),
                "expire_le": s.expire_le.isoformat(),
            }
            for s in sessions
        ],
        "journal": [
            {"action": j.action, "le": j.cree_le.isoformat(), "adresse_ip": j.adresse_ip}
            for j in journal
        ],
    }


@routeur.post(
    "/suppression/verification",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Vérifier mon mot de passe avant de faire effacer mes données dans chaque produit",
    # Même limite que la suppression : ces deux routes ne servent pas à deviner un mot de passe.
    dependencies=[Depends(LimiteDebit("suppression", nombre=10, secondes=600))],
)
async def verifier_avant_suppression(
    donnees: Suppression,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> Response:
    """Rien ne change : le mot de passe est seulement vérifié, pour que les produits n'effacent
    rien si la suppression du compte devait être refusée ensuite pour un mot de passe faux."""
    u = await _compte(session, principal)
    if not await asyncio.to_thread(_mot_de_passe_valide, u.mot_de_passe_hash, donnees.mot_de_passe):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Mot de passe incorrect")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@routeur.post(
    "/suppression",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Supprimer mon compte (anonymisé, numéro libéré, sessions coupées)",
    dependencies=[Depends(LimiteDebit("suppression", nombre=10, secondes=600))],
)
async def supprimer(
    donnees: Suppression,
    request: Request,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> Response:
    u = await _compte(session, principal)
    if not await asyncio.to_thread(_mot_de_passe_valide, u.mot_de_passe_hash, donnees.mot_de_passe):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Mot de passe incorrect")
    # L'annuaire garde le nom et le numéro de son équipe : il les efface d'abord. S'il ne répond
    # pas, rien n'est supprimé et la personne recommence.
    if await annuaire.connait(session, u) and not await annuaire.oublier(
        _parametres(request), u.id
    ):
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "La suppression ne peut pas se faire maintenant. Réessayez dans quelques minutes.",
        )
    maintenant = datetime.now(UTC)
    numero_telegram = await session.scalar(
        select(LiaisonTelegram.telephone).where(LiaisonTelegram.utilisateur_id == u.id)
    )
    numeros = [n for n in (u.telephone, numero_telegram) if n]
    await session.execute(delete(AccesTelegram).where(AccesTelegram.telephone.in_(numeros)))
    u.nom = NOM_SUPPRIME
    u.telephone = f"supprime-{u.id.hex[:11]}"  # le numéro peut servir à un nouveau compte
    u.mot_de_passe_hash = await asyncio.to_thread(_hacheur.hash, secrets.token_urlsafe(32))
    u.roles = []
    u.publications = []
    await session.execute(delete(TacheEquipe).where(TacheEquipe.compte_id == u.id))
    u.est_actif = False
    u.second_facteur_secret = u.second_facteur_actif_le = u.second_facteur_pas = None
    u.telephone_verifie_le = None
    await numero.oublier_anciens(session, u.id)
    for modele in (
        Consentement,
        Adhesion,
        CodeVerification,
        LiaisonTelegram,
        MessageTelegram,
        MessageSms,
        Conversation,
    ):
        await session.execute(delete(modele).where(modele.utilisateur_id == u.id))
    await session.execute(
        update(JetonRafraichissement)
        .where(
            JetonRafraichissement.utilisateur_id == u.id,
            JetonRafraichissement.revoque_le.is_(None),
        )
        .values(revoque_le=maintenant)
    )
    journaliser(
        session,
        JournalAudit,
        action="compte.supprime",
        acteur_id=u.id,
        objet_type="utilisateur",
        objet_id=u.id,
        adresse_ip=_ip(request),
    )
    await session.commit()
    reponse = Response(status_code=status.HTTP_204_NO_CONTENT)
    reponse.delete_cookie(
        NOM_COOKIE, path=CHEMIN_COOKIE, domain=_parametres(request).cookie_domaine
    )
    return reponse
