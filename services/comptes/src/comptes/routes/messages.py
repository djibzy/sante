"""« Écrire à l'équipe » : un visiteur laisse un message dans le site, sans passer par WhatsApp ni
Telegram, et y lit la réponse.

Avec un compte, la conversation y est rangée, et le bot prévient d'une réponse si Telegram est
relié. Sans compte, le navigateur garde une clé tirée au hasard, dont seule l'empreinte est en
base : perdue, la conversation ne se rouvre plus. La clé voyage dans le corps des requêtes, jamais
dans une adresse, donc dans aucun journal d'accès.

L'équipe répond avec le rôle `comptes:aide` et le second code. Aucune donnée de santé : la page le
demande, et l'équipe efface un message qui en contient."""

import hashlib
import secrets
from datetime import UTC, datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import ColumnElement, any_, func, literal, select
from sqlalchemy.ext.asyncio import AsyncSession

from comptes.config import ROLE_AIDE
from comptes.models import (
    Conversation,
    JournalAudit,
    LiaisonTelegram,
    MessageTelegram,
    MessageVisiteur,
    Utilisateur,
)
from comptes.routes.aide import aidant
from comptes.routes.auth import _ip, _parametres
from socle.audit import journaliser
from socle.db import session_db
from socle.limites import LimiteDebit
from socle.security import ROLE_ADMIN, Principal, principal_optionnel, principal_requis
from socle.telephones import NumeroInvalide, normaliser_telephone

routeur = APIRouter(prefix="/api/v1", tags=["écrire à l'équipe"])
# Par adresse : une salle ou un opérateur partage souvent la sienne.
OUVRIR = Depends(LimiteDebit("ecrire_ouvrir", nombre=10, secondes=3600))
ECRIRE = Depends(LimiteDebit("ecrire_message", nombre=60, secondes=3600))
LIRE = Depends(LimiteDebit("ecrire_lecture", nombre=600, secondes=3600))
MESSAGES_MAX = 100  # par conversation
SOURCE = "messages"

Texte = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
Sujet = Literal["question", "commande", "campagne", "compte", "probleme", "autre"]


class NouvelleConversation(BaseModel):
    nom: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]
    telephone: str = Field(default="", max_length=30)
    sujet: Sujet
    texte: Texte


class Acces(BaseModel):
    """La clé gardée par le navigateur, ou l'identifiant d'une conversation de son compte."""

    cle: str = Field(default="", max_length=64)
    id: UUID | None = None


class Suite(Acces):
    texte: Texte


class MessageVu(BaseModel):
    id: UUID
    equipe: bool
    texte: str
    efface: bool
    cree_le: datetime


class ConversationVue(BaseModel):
    id: UUID
    sujet: str
    cree_le: datetime
    messages: list[MessageVu]


class ConversationOuverte(ConversationVue):
    cle: str


class ConversationResume(BaseModel):
    id: UUID
    sujet: str
    dernier_le: datetime
    reponse_non_lue: bool


class ResumeEquipe(BaseModel):
    id: UUID
    nom: str
    sujet: str
    a_traiter: bool
    dernier_le: datetime
    apercu: str


class MessageEquipe(MessageVu):
    auteur: str


class ConversationEquipe(BaseModel):
    id: UUID
    nom: str
    telephone: str | None
    avec_compte: bool
    sujet: str
    a_traiter: bool
    messages: list[MessageEquipe]


class Reponse(BaseModel):
    texte: Texte


def _empreinte(cle: str) -> str:
    return hashlib.sha256(cle.encode()).hexdigest()


def _introuvable() -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, "Conversation introuvable ou effacée")


async def _messages(session: AsyncSession, conversation: Conversation) -> list[MessageVisiteur]:
    return list(
        await session.scalars(
            select(MessageVisiteur)
            .where(MessageVisiteur.conversation_id == conversation.id)
            .order_by(MessageVisiteur.id)
        )
    )


async def _vue(session: AsyncSession, conversation: Conversation) -> ConversationVue:
    return ConversationVue(
        id=conversation.id,
        sujet=conversation.sujet,
        cree_le=conversation.cree_le,
        messages=[
            MessageVu(id=m.id, equipe=m.equipe, texte=m.texte, efface=m.efface, cree_le=m.cree_le)
            for m in await _messages(session, conversation)
        ],
    )


async def _ouvrir_la_sienne(
    session: AsyncSession, acces: Acces, principal: Principal | None
) -> Conversation:
    """La même réponse pour une clé fausse, une conversation effacée ou celle d'un autre."""
    condition: ColumnElement[bool]
    if acces.cle:
        condition = Conversation.cle_empreinte == _empreinte(acces.cle)
    elif acces.id is not None and principal is not None:
        condition = (Conversation.id == acces.id) & (Conversation.utilisateur_id == principal.id)
    else:
        raise _introuvable()
    conversation = await session.scalar(select(Conversation).where(condition).with_for_update())
    if conversation is None:
        raise _introuvable()
    return conversation


def _ajouter(
    session: AsyncSession, conversation: Conversation, texte: str, nom: str, *, equipe: bool
) -> None:
    maintenant = datetime.now(UTC)
    session.add(
        MessageVisiteur(
            conversation_id=conversation.id,
            equipe=equipe,
            auteur_nom=nom,
            texte=texte,
            efface=False,
            cree_le=maintenant,
        )
    )
    conversation.dernier_le = maintenant
    conversation.a_traiter = not equipe
    conversation.reponse_non_lue = equipe


async def _prevenir_equipe(session: AsyncSession, request: Request) -> None:
    """Sans nom ni texte. Personne n'a le rôle d'aide : les administrateurs sont prévenus."""
    if not _parametres(request).telegram_actif:
        return
    for role in (ROLE_AIDE, ROLE_ADMIN):
        porteurs = list(
            await session.scalars(
                select(Utilisateur.id).where(
                    Utilisateur.est_actif.is_(True), literal(role) == any_(Utilisateur.roles)
                )
            )
        )
        if porteurs:
            break
    await _telegram(
        session,
        porteurs,
        "Un visiteur a écrit à l'équipe. Sa conversation attend dans « Messages des visiteurs », "
        "sur le site de Yasal Santé.",
    )


async def _telegram(session: AsyncSession, comptes: list[UUID], texte: str) -> None:
    relies = await session.scalars(
        select(LiaisonTelegram.utilisateur_id).where(LiaisonTelegram.utilisateur_id.in_(comptes))
    )
    for compte in relies:
        session.add(MessageTelegram(utilisateur_id=compte, source=SOURCE, texte=texte))


# --- Le visiteur --------------------------------------------------------------------------------


@routeur.post(
    "/ecrire",
    status_code=status.HTTP_201_CREATED,
    summary="Écrire à l'équipe, avec ou sans compte",
    dependencies=[OUVRIR],
)
async def ouvrir(
    saisie: NouvelleConversation,
    request: Request,
    principal: Principal | None = Depends(principal_optionnel),
    session: AsyncSession = Depends(session_db),
) -> ConversationOuverte:
    telephone = None
    if saisie.telephone.strip():
        try:
            telephone = normaliser_telephone(
                saisie.telephone, _parametres(request).region_telephone
            )
        except NumeroInvalide as exc:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    cle = secrets.token_urlsafe(32)
    conversation = Conversation(
        nom=saisie.nom,
        telephone=telephone,
        sujet=saisie.sujet,
        cle_empreinte=_empreinte(cle),
        utilisateur_id=principal.id if principal else None,
        a_traiter=True,
        reponse_non_lue=False,
        dernier_le=datetime.now(UTC),
    )
    session.add(conversation)
    await session.flush()
    _ajouter(session, conversation, saisie.texte, saisie.nom, equipe=False)
    await _prevenir_equipe(session, request)
    await session.commit()
    return ConversationOuverte(cle=cle, **(await _vue(session, conversation)).model_dump())


@routeur.get("/ecrire/miennes", summary="Mes conversations avec l'équipe")
async def miennes(
    principal: Principal = Depends(principal_requis), session: AsyncSession = Depends(session_db)
) -> list[ConversationResume]:
    lignes = await session.scalars(
        select(Conversation)
        .where(Conversation.utilisateur_id == principal.id)
        .order_by(Conversation.dernier_le.desc())
        .limit(20)
    )
    return [
        ConversationResume(
            id=c.id, sujet=c.sujet, dernier_le=c.dernier_le, reponse_non_lue=c.reponse_non_lue
        )
        for c in lignes
    ]


@routeur.post("/ecrire/lecture", summary="Relire sa conversation", dependencies=[LIRE])
async def relire(
    acces: Acces,
    principal: Principal | None = Depends(principal_optionnel),
    session: AsyncSession = Depends(session_db),
) -> ConversationVue:
    """En POST : la clé n'a rien à faire dans une adresse."""
    conversation = await _ouvrir_la_sienne(session, acces, principal)
    conversation.reponse_non_lue = False
    vue = await _vue(session, conversation)
    await session.commit()
    return vue


@routeur.post("/ecrire/suite", summary="Continuer sa conversation", dependencies=[ECRIRE])
async def continuer(
    suite: Suite,
    request: Request,
    principal: Principal | None = Depends(principal_optionnel),
    session: AsyncSession = Depends(session_db),
) -> ConversationVue:
    conversation = await _ouvrir_la_sienne(session, suite, principal)
    nombre = await session.scalar(
        select(func.count()).where(MessageVisiteur.conversation_id == conversation.id)
    )
    if (nombre or 0) >= MESSAGES_MAX:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Cette conversation est trop longue : ouvrez-en une autre"
        )
    attendait = conversation.a_traiter
    _ajouter(session, conversation, suite.texte, conversation.nom, equipe=False)
    if not attendait:  # une seule alerte tant que l'équipe n'a pas répondu
        await _prevenir_equipe(session, request)
    await session.commit()
    return await _vue(session, conversation)


@routeur.post(
    "/ecrire/effacement",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Effacer sa conversation",
    dependencies=[ECRIRE],
)
async def effacer(
    acces: Acces,
    principal: Principal | None = Depends(principal_optionnel),
    session: AsyncSession = Depends(session_db),
) -> None:
    await session.delete(await _ouvrir_la_sienne(session, acces, principal))
    await session.commit()


# --- L'équipe -----------------------------------------------------------------------------------


async def _trouver(session: AsyncSession, identifiant: UUID) -> Conversation:
    conversation = await session.get(Conversation, identifiant, with_for_update=True)
    if conversation is None:
        raise _introuvable()
    return conversation


def _tracer(
    session: AsyncSession, request: Request, principal: Principal, action: str, objet: UUID
) -> None:
    journaliser(
        session,
        JournalAudit,
        action=action,
        acteur_id=principal.id,
        objet_type="conversation",
        objet_id=objet,
        adresse_ip=_ip(request),
    )


async def _vue_equipe(session: AsyncSession, c: Conversation) -> ConversationEquipe:
    return ConversationEquipe(
        id=c.id,
        nom=c.nom,
        telephone=c.telephone,
        avec_compte=c.utilisateur_id is not None,
        sujet=c.sujet,
        a_traiter=c.a_traiter,
        messages=[
            MessageEquipe(
                id=m.id,
                equipe=m.equipe,
                auteur=m.auteur_nom,
                texte=m.texte,
                efface=m.efface,
                cree_le=m.cree_le,
            )
            for m in await _messages(session, c)
        ],
    )


@routeur.get("/aide-messages", summary="Les conversations, celles qui attendent d'abord")
async def lister(
    _: Principal = Depends(aidant), session: AsyncSession = Depends(session_db)
) -> list[ResumeEquipe]:
    dernier = (
        select(MessageVisiteur.texte)
        .where(MessageVisiteur.conversation_id == Conversation.id)
        .order_by(MessageVisiteur.id.desc())
        .limit(1)
        .correlate(Conversation)
        .scalar_subquery()
    )
    lignes = await session.execute(
        select(Conversation, dernier)
        .order_by(Conversation.a_traiter.desc(), Conversation.dernier_le.desc())
        .limit(100)
    )
    return [
        ResumeEquipe(
            id=c.id,
            nom=c.nom,
            sujet=c.sujet,
            a_traiter=c.a_traiter,
            dernier_le=c.dernier_le,
            apercu=(texte or "")[:120],
        )
        for c, texte in lignes
    ]


@routeur.get("/aide-messages/{conversation_id}", summary="Lire une conversation")
async def lire(
    conversation_id: UUID,
    request: Request,
    principal: Principal = Depends(aidant),
    session: AsyncSession = Depends(session_db),
) -> ConversationEquipe:
    conversation = await _trouver(session, conversation_id)
    _tracer(session, request, principal, "conversation.lue", conversation.id)
    vue = await _vue_equipe(session, conversation)
    await session.commit()
    return vue


@routeur.post("/aide-messages/{conversation_id}/reponse", summary="Répondre au visiteur")
async def repondre(
    conversation_id: UUID,
    reponse: Reponse,
    request: Request,
    principal: Principal = Depends(aidant),
    session: AsyncSession = Depends(session_db),
) -> ConversationEquipe:
    conversation = await _trouver(session, conversation_id)
    deja_prevenu = conversation.reponse_non_lue
    _ajouter(session, conversation, reponse.texte, principal.nom[:120], equipe=True)
    _tracer(session, request, principal, "conversation.reponse", conversation.id)
    if (
        conversation.utilisateur_id is not None
        and not deja_prevenu
        and _parametres(request).telegram_actif
    ):
        await _telegram(
            session,
            [conversation.utilisateur_id],
            "L'équipe de Yasal Santé vous a répondu. Lisez la réponse sur le site, dans « Écrire à "
            "l'équipe », avec votre compte.",
        )
    await session.commit()
    return await _vue_equipe(session, conversation)


@routeur.post("/aide-messages/{conversation_id}/classement", summary="Classer sans répondre")
async def classer(
    conversation_id: UUID,
    request: Request,
    principal: Principal = Depends(aidant),
    session: AsyncSession = Depends(session_db),
) -> ConversationEquipe:
    conversation = await _trouver(session, conversation_id)
    conversation.a_traiter = False
    _tracer(session, request, principal, "conversation.classee", conversation.id)
    await session.commit()
    return await _vue_equipe(session, conversation)


@routeur.delete(
    "/aide-messages/{conversation_id}/messages/{message_id}",
    summary="Effacer le texte d'un message : il parle de santé, ou d'une autre personne",
)
async def effacer_texte(
    conversation_id: UUID,
    message_id: UUID,
    request: Request,
    principal: Principal = Depends(aidant),
    session: AsyncSession = Depends(session_db),
) -> ConversationEquipe:
    conversation = await _trouver(session, conversation_id)
    message = await session.get(MessageVisiteur, message_id)
    if message is None or message.conversation_id != conversation.id:
        raise _introuvable()
    message.texte, message.efface = "", True
    _tracer(session, request, principal, "conversation.texte_efface", conversation.id)
    await session.commit()
    return await _vue_equipe(session, conversation)
