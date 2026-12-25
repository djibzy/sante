"""« Aider une personne » : ce que l'équipe faisait en ligne de commande, depuis un écran.

Réservé au rôle `comptes:aide` (et à l'administrateur), session ouverte avec le second code. Chaque
geste demande comment la personne a été reconnue, est tracé, et la personne en est prévenue par le
bot si son compte y est relié. Un compte de l'équipe ne s'aide que par l'administrateur : sinon, qui
aide pourrait prendre la place de qui dirige."""

from datetime import UTC, datetime
from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from comptes import annuaire, codes, numero
from comptes.config import ROLE_AIDE, ROLES_EQUIPE
from comptes.models import (
    JetonRafraichissement,
    JournalAudit,
    LiaisonTelegram,
    Utilisateur,
)
from comptes.outils import SECOURS_MINUTES
from comptes.routes.auth import _ip, _parametres
from socle.audit import journaliser
from socle.db import session_db
from socle.limites import LimiteParCompte
from socle.security import ROLE_ADMIN, SECOND_CODE_EXIGE, Principal, principal_requis
from socle.telephones import NumeroInvalide, normaliser_telephone

routeur = APIRouter(prefix="/api/v1/aide-comptes", tags=["aide aux comptes"])


def aidant(principal: Principal = Depends(principal_requis)) -> Principal:
    if not principal.a_role(ROLE_AIDE):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Accès réservé à l'équipe")
    if not principal.second_facteur:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            {"code": "second_facteur_exige", "message": SECOND_CODE_EXIGE},
        )
    return principal


LIMITE_GESTE = Depends(LimiteParCompte("aide_geste", nombre=30, secondes=3600))


class Recherche(BaseModel):
    telephone: str = Field(min_length=6, max_length=30)


class Geste(BaseModel):
    reconnu: Literal["en_personne", "rappel", "connaissance"] = Field(
        description="Comment la personne a été reconnue : en face, rappelée à son numéro, ou connue"
    )


class NouveauNumero(Geste):
    telephone: str = Field(min_length=6, max_length=30)


class Fiche(BaseModel):
    id: UUID
    nom: str
    telephone: str
    cree_le: datetime
    derniere_connexion: datetime | None
    bloque_jusqua: datetime | None
    second_code: bool
    telegram: bool
    numero_confirme: bool
    equipe: bool
    modifiable: bool = Field(description="Faux : son propre compte, ou un compte de l'équipe")


class CodeDeSecours(BaseModel):
    code: str
    minutes: int


class GesteFait(BaseModel):
    le: datetime
    par: str
    action: str
    pour: str
    reconnu: str


def _modifiable(u: Utilisateur, principal: Principal) -> bool:
    equipe = bool(ROLES_EQUIPE.intersection(u.roles))
    return u.id != principal.id and (not equipe or ROLE_ADMIN in principal.roles)


async def _fiche(session: AsyncSession, u: Utilisateur, principal: Principal) -> Fiche:
    relie = await session.scalar(
        select(LiaisonTelegram.id).where(LiaisonTelegram.utilisateur_id == u.id)
    )
    bloque = u.verrouille_jusqua
    return Fiche(
        id=u.id,
        nom=u.nom,
        telephone=u.telephone,
        cree_le=u.cree_le,
        derniere_connexion=u.derniere_connexion,
        bloque_jusqua=bloque if bloque and bloque > datetime.now(UTC) else None,
        second_code=u.second_facteur_actif,
        telegram=relie is not None,
        numero_confirme=u.telephone_verifie,
        equipe=bool(ROLES_EQUIPE.intersection(u.roles)),
        modifiable=_modifiable(u, principal),
    )


def _numero(request: Request, brut: str) -> str:
    try:
        return normaliser_telephone(brut, _parametres(request).region_telephone)
    except NumeroInvalide as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc


@routeur.post(
    "/recherche",
    summary="Trouver un compte par son numéro exact",
    dependencies=[Depends(LimiteParCompte("aide_recherche", nombre=60, secondes=3600))],
)
async def rechercher(
    demande: Recherche,
    request: Request,
    principal: Principal = Depends(aidant),
    session: AsyncSession = Depends(session_db),
) -> Fiche:
    """En POST : un numéro n'a rien à faire dans l'adresse d'une page ni dans un journal d'accès."""
    telephone = _numero(request, demande.telephone)
    u = await session.scalar(select(Utilisateur).where(Utilisateur.telephone == telephone))
    if u is None or not u.est_actif:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Aucun compte à ce numéro")
    _tracer(session, request, principal, u, "aide.compte_ouvert")
    fiche = await _fiche(session, u, principal)
    await session.commit()
    return fiche


def _tracer(
    session: AsyncSession,
    request: Request,
    principal: Principal,
    u: Utilisateur,
    action: str,
    **details: Any,
) -> None:
    journaliser(
        session,
        JournalAudit,
        action=action,
        acteur_id=principal.id,
        objet_type="utilisateur",
        objet_id=u.id,
        details=details,
        adresse_ip=_ip(request),
    )


async def _a_aider(session: AsyncSession, compte_id: UUID, principal: Principal) -> Utilisateur:
    u = await session.get(Utilisateur, compte_id, with_for_update=True)
    if u is None or not u.est_actif:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Compte introuvable")
    if u.id == principal.id:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Votre propre compte se règle dans « Mon compte »"
        )
    if not _modifiable(u, principal):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Compte de l'équipe : seul l'administrateur peut l'aider",
        )
    return u


async def _couper(session: AsyncSession, u: Utilisateur) -> None:
    await session.execute(
        update(JetonRafraichissement)
        .where(
            JetonRafraichissement.utilisateur_id == u.id,
            JetonRafraichissement.revoque_le.is_(None),
        )
        .values(revoque_le=datetime.now(UTC))
    )


async def _prevenir(session: AsyncSession, u: Utilisateur, fait: str) -> None:
    await numero.prevenir(
        session,
        u,
        f"L'équipe de Yasal Santé {fait}, à votre demande. Vous n'avez rien demandé ? Écrivez-nous "
        "tout de suite.",
    )


@routeur.post(
    "/{compte_id}/code-de-secours",
    summary="Un code à lire à la personne qui a oublié son mot de passe",
    dependencies=[LIMITE_GESTE],
)
async def code_de_secours(
    compte_id: UUID,
    geste: Geste,
    request: Request,
    principal: Principal = Depends(aidant),
    session: AsyncSession = Depends(session_db),
) -> CodeDeSecours:
    u = await _a_aider(session, compte_id, principal)
    code = await codes.creer(
        session,
        u,
        "mot_de_passe",
        _parametres(request),
        validite_minutes=SECOURS_MINUTES,
        sans_limite=True,
    )
    assert code is not None  # sans limite horaire, il y en a toujours un
    _tracer(session, request, principal, u, "aide.code_de_secours", reconnu=geste.reconnu)
    await _prevenir(session, u, "a préparé un code pour choisir un nouveau mot de passe")
    await session.commit()
    return CodeDeSecours(code=code, minutes=SECOURS_MINUTES)


@routeur.post(
    "/{compte_id}/retrait-second-code",
    summary="Retirer le second code d'une personne qui a perdu son téléphone",
    dependencies=[LIMITE_GESTE],
)
async def retirer_second_code(
    compte_id: UUID,
    geste: Geste,
    request: Request,
    principal: Principal = Depends(aidant),
    session: AsyncSession = Depends(session_db),
) -> Fiche:
    u = await _a_aider(session, compte_id, principal)
    if not u.second_facteur_secret:
        raise HTTPException(status.HTTP_409_CONFLICT, "Ce compte n'a pas de second code")
    u.second_facteur_secret = u.second_facteur_actif_le = u.second_facteur_pas = None
    await _couper(session, u)
    _tracer(session, request, principal, u, "aide.second_code_retire", reconnu=geste.reconnu)
    await _prevenir(session, u, "a retiré le second code de votre compte")
    fiche = await _fiche(session, u, principal)
    await session.commit()
    return fiche


@routeur.post(
    "/{compte_id}/deblocage",
    summary="Débloquer un compte après trop d'essais",
    dependencies=[LIMITE_GESTE],
)
async def debloquer(
    compte_id: UUID,
    geste: Geste,
    request: Request,
    principal: Principal = Depends(aidant),
    session: AsyncSession = Depends(session_db),
) -> Fiche:
    u = await _a_aider(session, compte_id, principal)
    u.verrouille_jusqua = None
    u.echecs_connexion = 0
    _tracer(session, request, principal, u, "aide.debloque", reconnu=geste.reconnu)
    fiche = await _fiche(session, u, principal)
    await session.commit()
    return fiche


@routeur.post(
    "/{compte_id}/numero",
    summary="Changer le numéro d'une personne qui a perdu le sien",
    dependencies=[LIMITE_GESTE],
)
async def changer_numero(
    compte_id: UUID,
    demande: NouveauNumero,
    request: Request,
    principal: Principal = Depends(aidant),
    session: AsyncSession = Depends(session_db),
) -> Fiche:
    """Le nouveau numéro reste « non confirmé » : la personne le confirme elle-même."""
    u = await _a_aider(session, compte_id, principal)
    telephone = _numero(request, demande.telephone)
    if telephone == u.telephone:
        raise HTTPException(status.HTTP_409_CONFLICT, "C'est déjà le numéro de ce compte")
    try:
        await numero.poser(
            session,
            u,
            telephone,
            moyen="equipe",
            confirme=False,
            acteur_id=principal.id,
            adresse_ip=_ip(request),
        )
    except numero.NumeroPris as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, "Un autre compte a déjà ce numéro") from exc
    await _couper(session, u)
    _tracer(session, request, principal, u, "aide.numero_change", reconnu=demande.reconnu)
    fiche = await _fiche(session, u, principal)
    equipe, identite = await annuaire.connait(session, u), (u.id, u.nom, u.telephone)
    await session.commit()
    if equipe:
        await annuaire.changer(_parametres(request), *identite)
    return fiche


@routeur.get("/journal", summary="Les derniers gestes de l'équipe (administrateur)")
async def journal(
    principal: Principal = Depends(aidant), session: AsyncSession = Depends(session_db)
) -> list[GesteFait]:
    if ROLE_ADMIN not in principal.roles:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Réservé à l'administrateur")
    lignes = list(
        await session.scalars(
            select(JournalAudit)
            .where(JournalAudit.action.startswith("aide."))
            .order_by(JournalAudit.cree_le.desc())
            .limit(100)
        )
    )
    concernes = {x.acteur_id for x in lignes if x.acteur_id} | {
        UUID(x.objet_id) for x in lignes if x.objet_id
    }
    noms = {
        compte: nom
        for compte, nom in (
            await session.execute(
                select(Utilisateur.id, Utilisateur.nom).where(Utilisateur.id.in_(concernes))
            )
        ).all()
    }
    return [
        GesteFait(
            le=x.cree_le,
            par=noms.get(x.acteur_id, "") if x.acteur_id else "",
            action=x.action.removeprefix("aide."),
            pour=noms.get(UUID(x.objet_id), "") if x.objet_id else "",
            reconnu=x.details.get("reconnu", ""),
        )
        for x in lignes
    ]
