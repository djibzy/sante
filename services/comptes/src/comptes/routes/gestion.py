"""L'espace de gestion : la direction (rôle « admin ») voit son équipe, dit ce que chacun met en
ligne sans son accord, confie des tâches et envoie un rappel. Chaque personne lit ses tâches.

Les demandes d'accord et les brouillons vivent dans chaque outil (`socle.publication`) : l'écran les
lit là-bas, Comptes n'en garde rien."""

from datetime import UTC, date, datetime, timedelta
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import any_, func, literal, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from comptes.config import ROLES_EQUIPE
from comptes.models import (
    JournalAudit,
    LiaisonTelegram,
    MessageTelegram,
    TacheEquipe,
    Utilisateur,
)
from comptes.routes.auth import _parametres
from socle.audit import journaliser
from socle.db import session_db
from socle.limites import LimiteParCompte
from socle.publication import GENRES, direction
from socle.security import ROLE_ADMIN, Principal, principal_requis

routeur = APIRouter(prefix="/api/v1/gestion", tags=["gestion de l'équipe"])
RAPPEL = "gestion.rappel"


class Genre(BaseModel):
    code: str
    nom: str


class Personne(BaseModel):
    compte_id: UUID
    nom: str
    telephone: str
    roles: list[str]
    direction: bool
    publications: list[str]
    telegram: bool = Field(description="Son compte est relié au bot : un rappel lui arrive")


class Tache(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    compte_id: UUID
    titre: str
    details: str
    echeance: date | None
    fait_le: datetime | None
    cree_le: datetime


class Espace(BaseModel):
    genres: list[Genre]
    equipe: list[Personne]
    taches: list[Tache]
    rappels: dict[str, datetime] = Field(description="Dernier rappel, par brouillon ou tâche")


class Autorisations(BaseModel):
    publications: list[str] = Field(max_length=len(GENRES))


class SaisieTache(BaseModel):
    compte_id: UUID
    titre: str = Field(min_length=3, max_length=160)
    details: str = Field(default="", max_length=1000)
    echeance: date | None = None


class Rappel(BaseModel):
    compte_id: UUID
    objet: UUID = Field(description="Le brouillon ou la tâche")
    texte: str = Field(min_length=3, max_length=600)


class RappelEnvoye(BaseModel):
    telegram: bool = Field(description="Faux : compte non relié, à écrire par WhatsApp")
    telephone: str
    le: datetime


async def _personne(session: AsyncSession, compte_id: UUID, *, verrou: bool = False) -> Utilisateur:
    u = await session.get(Utilisateur, compte_id, with_for_update=verrou)
    if u is None or not u.est_actif:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Compte introuvable")
    return u


async def _ecrire(request: Request, session: AsyncSession, compte_id: UUID, texte: str) -> bool:
    """Par le bot, si le compte y est relié. Part avec la transaction en cours."""
    if not _parametres(request).telegram_actif:
        return False
    relie = await session.scalar(
        select(LiaisonTelegram.id).where(LiaisonTelegram.utilisateur_id == compte_id)
    )
    if relie is None:
        return False
    session.add(MessageTelegram(utilisateur_id=compte_id, source="gestion", texte=texte))
    return True


@routeur.get("", summary="Mon équipe, ce que chacun publie seul, et les tâches")
async def espace(
    request: Request,
    _: Principal = Depends(direction),
    session: AsyncSession = Depends(session_db),
) -> Espace:
    """L'équipe : les comptes qui ont un rôle, un droit de publier ou une tâche. La direction de
    Campagnes, dont les accès vivent dans Campagnes, est ajoutée par l'écran."""
    actif = _parametres(request).telegram_actif
    lignes = await session.execute(
        select(Utilisateur, LiaisonTelegram.id)
        .outerjoin(LiaisonTelegram, LiaisonTelegram.utilisateur_id == Utilisateur.id)
        .where(
            Utilisateur.est_actif.is_(True),
            or_(
                *(literal(role) == any_(Utilisateur.roles) for role in sorted(ROLES_EQUIPE)),
                func.cardinality(Utilisateur.publications) > 0,
                Utilisateur.id.in_(select(TacheEquipe.compte_id)),
            ),
        )
        .order_by(func.lower(Utilisateur.nom), Utilisateur.id)
    )
    il_y_a_un_mois = datetime.now(UTC) - timedelta(days=30)
    taches = await session.scalars(
        select(TacheEquipe)
        .where(or_(TacheEquipe.fait_le.is_(None), TacheEquipe.fait_le > il_y_a_un_mois))
        .order_by(
            TacheEquipe.fait_le.desc().nulls_first(),
            TacheEquipe.echeance.asc().nulls_last(),
            TacheEquipe.id,
        )
        .limit(300)
    )
    rappels = await session.execute(
        select(JournalAudit.objet_id, func.max(JournalAudit.cree_le))
        .where(JournalAudit.action == RAPPEL, JournalAudit.cree_le > il_y_a_un_mois)
        .group_by(JournalAudit.objet_id)
    )
    return Espace(
        genres=[Genre(code=code, nom=nom) for code, nom in GENRES.items()],
        equipe=[
            Personne(
                compte_id=u.id,
                nom=u.nom,
                telephone=u.telephone,
                roles=[r for r in u.roles if r in ROLES_EQUIPE],
                direction=ROLE_ADMIN in u.roles,
                publications=[g for g in GENRES if g in u.publications],
                telegram=actif and liaison is not None,
            )
            for u, liaison in lignes.all()
        ],
        taches=[Tache.model_validate(t) for t in taches],
        rappels={objet: le for objet, le in rappels.all() if objet},
    )


@routeur.put("/equipe/{compte_id}/publications", summary="Ce que cette personne publie seule")
async def autoriser(
    compte_id: UUID,
    saisie: Autorisations,
    principal: Principal = Depends(direction),
    session: AsyncSession = Depends(session_db),
) -> Autorisations:
    """Vaut à son prochain jeton : un quart d'heure au plus."""
    if set(saisie.publications) - set(GENRES):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Publication inconnue")
    u = await _personne(session, compte_id, verrou=True)
    apres = [g for g in GENRES if g in saisie.publications]
    if set(apres) != set(u.publications):
        journaliser(
            session,
            JournalAudit,
            action="gestion.publications",
            acteur_id=principal.id,
            objet_type="utilisateur",
            objet_id=u.id,
            details={"avant": u.publications, "apres": apres},
        )
        u.publications = apres
        await session.commit()
    return Autorisations(publications=apres)


@routeur.post("/taches", status_code=status.HTTP_201_CREATED, summary="Confier une tâche")
async def confier(
    saisie: SaisieTache,
    request: Request,
    principal: Principal = Depends(direction),
    session: AsyncSession = Depends(session_db),
) -> Tache:
    await _personne(session, saisie.compte_id)
    tache = TacheEquipe(**saisie.model_dump(), cree_par=principal.id)
    session.add(tache)
    await session.flush()
    _tracer(session, principal, "gestion.tache_confiee", tache)
    if saisie.compte_id != principal.id:
        fin = f" Pour le {saisie.echeance:%d/%m/%Y}." if saisie.echeance else ""
        await _ecrire(
            request, session, saisie.compte_id, f"Une tâche pour vous : {tache.titre}.{fin}"
        )
    await session.commit()
    return Tache.model_validate(tache)


def _tracer(session: AsyncSession, principal: Principal, action: str, tache: TacheEquipe) -> None:
    journaliser(
        session,
        JournalAudit,
        action=action,
        acteur_id=principal.id,
        objet_type="tache",
        objet_id=tache.id,
    )


@routeur.get("/taches/miennes", summary="Ce qu'on m'a confié")
async def mes_taches(
    principal: Principal = Depends(principal_requis), session: AsyncSession = Depends(session_db)
) -> list[Tache]:
    lignes = await session.scalars(
        select(TacheEquipe)
        .where(TacheEquipe.compte_id == principal.id)
        .order_by(
            TacheEquipe.fait_le.desc().nulls_first(),
            TacheEquipe.echeance.asc().nulls_last(),
            TacheEquipe.id,
        )
        .limit(50)
    )
    return [Tache.model_validate(t) for t in lignes]


async def _tache(session: AsyncSession, tache_id: UUID, principal: Principal) -> TacheEquipe:
    """La sienne, ou n'importe laquelle pour la direction."""
    tache = await session.get(TacheEquipe, tache_id, with_for_update=True)
    if tache is None or (tache.compte_id != principal.id and ROLE_ADMIN not in principal.roles):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tâche introuvable")
    return tache


@routeur.post("/taches/{tache_id}/fait", summary="C'est fait, ou finalement non")
async def terminer(
    tache_id: UUID,
    fait: bool = True,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> Tache:
    tache = await _tache(session, tache_id, principal)
    if fait != (tache.fait_le is not None):
        tache.fait_le = datetime.now(UTC) if fait else None
        _tracer(
            session, principal, "gestion.tache_faite" if fait else "gestion.tache_rouverte", tache
        )
        await session.commit()
    return Tache.model_validate(tache)


@routeur.delete(
    "/taches/{tache_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Retirer une tâche"
)
async def retirer(
    tache_id: UUID,
    principal: Principal = Depends(direction),
    session: AsyncSession = Depends(session_db),
) -> None:
    tache = await _tache(session, tache_id, principal)
    _tracer(session, principal, "gestion.tache_retiree", tache)
    await session.delete(tache)
    await session.commit()


@routeur.post(
    "/rappels",
    summary="Rappeler à une personne ce qu'elle a à finir",
    dependencies=[Depends(LimiteParCompte("gestion_rappel", nombre=60, secondes=3600))],
)
async def rappeler(
    rappel: Rappel,
    request: Request,
    principal: Principal = Depends(direction),
    session: AsyncSession = Depends(session_db),
) -> RappelEnvoye:
    """Compte non relié au bot : rien ne part, l'écran propose d'écrire par WhatsApp."""
    u = await _personne(session, rappel.compte_id)
    telegram = await _ecrire(request, session, u.id, rappel.texte)
    maintenant = datetime.now(UTC)
    if telegram:
        journaliser(
            session,
            JournalAudit,
            action=RAPPEL,
            acteur_id=principal.id,
            objet_type="rappel",
            objet_id=rappel.objet,
            details={"compte": str(u.id)},
        )
        await session.commit()
    return RappelEnvoye(telegram=telegram, telephone=u.telephone, le=maintenant)
