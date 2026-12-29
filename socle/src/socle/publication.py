"""L'accord avant de mettre en ligne, commun à tous les outils.

La direction (rôle « admin ») choisit, dans son espace de gestion, ce que chaque membre de l'équipe
publie seul : la liste voyage dans le jeton (`Principal.publie`), signée par Comptes. Sans ce droit,
rien ne change en ligne : le geste est gardé tel quel dans `demandes_publication`, puis rejoué si la
direction l'accepte. Le refus se fait donc au serveur, jamais seulement à l'écran.

Chaque service déclare ses gestes (`Geste`), ses brouillons et ce qui attend une vérification, et
reçoit les routes `/api/v1/accords`. Une demande ne garde aucun nom : seulement des comptes.
"""

import logging
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import CheckConstraint, DateTime, Index, String, Uuid, select, text
from sqlalchemy.dialects.postgresql import JSONB, distinct_on
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, declared_attr, mapped_column

from socle.audit import JournalAuditMixin, journaliser
from socle.db import IdMixin, session_db
from socle.security import (
    ROLE_ADMIN,
    Principal,
    principal_requis,
    refus_second_code,
    second_code_manquant,
)

journal = logging.getLogger("socle.publication")

# Ce qui se publie dans chaque outil. Comptes refuse un code absent de cette liste.
GENRES: dict[str, str] = {
    "annuaire:fiche": "Fiches de centres de santé",
    "professionnels:annonce": "Offres d'emploi et formations",
    "formation:serie": "Exercices, quiz et examens",
    "formation:fiche": "Fiches de cours",
    "campagnes:mission": "Missions des bénévoles",
}

EN_ATTENTE, APPROUVEE, RENVOYEE, ANNULEE = "en_attente", "approuvee", "renvoyee", "annulee"
ETATS = (EN_ATTENTE, APPROUVEE, RENVOYEE, ANNULEE)
A_CHANGE = "Le contenu vient de changer. Rechargez la page et relisez-le avant de décider."


class DemandePublicationMixin(IdMixin):
    __tablename__ = "demandes_publication"

    @declared_attr.directive
    def __table_args__(cls) -> tuple[Any, ...]:  # noqa: N805
        return (
            CheckConstraint(f"etat IN ({', '.join(repr(e) for e in ETATS)})", name="etat_valide"),
            Index(
                "uq_demandes_publication_en_attente",
                "geste",
                "objet_id",
                unique=True,
                postgresql_where=text("etat = 'en_attente'"),
            ),
        )

    genre: Mapped[str] = mapped_column(String(40), nullable=False)
    geste: Mapped[str] = mapped_column(String(60), nullable=False)
    objet_id: Mapped[UUID] = mapped_column(Uuid, index=True, nullable=False)
    titre: Mapped[str] = mapped_column(String(200), nullable=False)
    corps: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    auteur_id: Mapped[UUID] = mapped_column(Uuid, index=True, nullable=False)
    etat: Mapped[str] = mapped_column(String(12), index=True, nullable=False, default=EN_ATTENTE)
    motif: Mapped[str] = mapped_column(String(500), nullable=False, default="", server_default="")
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    decide_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decide_par: Mapped[UUID | None] = mapped_column(Uuid)


class Ligne(BaseModel):
    """Ce que la direction lit avant de décider. `avant` : la valeur en ligne, si elle change."""

    nom: str
    valeur: str
    avant: str | None = None


@dataclass
class Apercu:
    chemin: str  # où l'ouvrir, sur le site de l'outil
    version: datetime | None  # dernière modification de l'objet
    lignes: list[Ligne] = field(default_factory=list)


@dataclass(frozen=True)
class Geste:
    """Un geste qui met en ligne. `apercu` rend None si l'objet n'existe plus ; `rejouer` appelle la
    route d'origine au nom de l'auteur, et la laisse valider la transaction."""

    genre: str
    nom: str
    apercu: Callable[[AsyncSession, Any], Awaitable[Apercu | None]]
    rejouer: Callable[[Request, AsyncSession, Principal, Any], Awaitable[Any]]


class Brouillon(BaseModel):
    id: UUID
    titre: str
    genre: str
    chemin: str
    auteur_id: UUID | None = None
    modifie_le: datetime
    reste: str = Field(default="", description="Ce qu'il manque pour finir")


class File(BaseModel):
    """Ce qui attend une vérification dans l'outil lui-même (inscriptions, signalements…)."""

    nom: str
    nombre: int
    chemin: str


class Demande(BaseModel):
    id: UUID
    genre: str
    nom: str
    titre: str
    auteur_id: UUID | None
    cree_le: datetime
    etat: str
    motif: str = ""
    decide_le: datetime | None = None
    chemin: str = ""
    version: datetime | None = None
    lignes: list[Ligne] = []


class Tableau(BaseModel):
    a_approuver: list[Demande]
    brouillons: list[Brouillon]
    files: list[File]


class Decision(BaseModel):
    accepte: bool
    motif: str = Field(default="", max_length=500)
    version: datetime | None = Field(default=None, description="Celle de l'aperçu qui a été lu")


class AccordDemande(HTTPException):
    """Le geste est enregistré et attend l'accord. Ce n'est pas une erreur de la personne, mais la
    réponse n'est pas celle du geste : un code à part, que les écrans reconnaissent."""

    def __init__(self, demande_id: UUID) -> None:
        super().__init__(
            status.HTTP_403_FORBIDDEN,
            {
                "code": "accord_demande",
                "demande": str(demande_id),
                "message": "Envoyé. Rien n'est encore en ligne : la direction doit donner son "
                "accord. Vous serez prévenu de sa réponse.",
            },
        )


def direction(request: Request, principal: Principal = Depends(principal_requis)) -> Principal:
    """Le rôle « admin » en propre : aucun rôle d'un outil ne donne l'accord."""
    if ROLE_ADMIN not in principal.roles:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Réservé à la direction")
    if second_code_manquant(request, principal):
        raise refus_second_code()
    return principal


async def _ecrire(request: Request, chemin: str, corps: dict[str, Any]) -> None:
    """Prévenir par le bot. Comptes absent ou en panne : la demande reste, sans message."""
    p = request.app.state.parametres
    adresse, cle = getattr(p, "url_comptes", ""), getattr(p, "cle_services", None)
    if not (adresse and cle and cle.get_secret_value()):
        return
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            reponse = await client.post(
                adresse.rstrip("/") + chemin,
                headers={"X-Cle-Service": cle.get_secret_value()},
                json=corps,
            )
            reponse.raise_for_status()
    except httpx.HTTPError as exc:
        journal.warning("Comptes ne répond pas (%s) : %s", chemin, type(exc).__name__)


async def prevenir_direction(request: Request, source: str, texte: str) -> None:
    await _ecrire(request, "/interne/v1/direction/messages", {"source": source, "texte": texte})


async def _rien(_: AsyncSession, __: Request) -> list[Any]:
    return []


class Accords:
    def __init__(
        self,
        *,
        service: str,
        modele: type[Any],
        audit: Callable[..., JournalAuditMixin],
        gestes: dict[str, Geste],
        brouillons: Callable[[AsyncSession, Request], Awaitable[Sequence[Brouillon]]] = _rien,
        files: Callable[[AsyncSession, Request], Awaitable[Sequence[File]]] = _rien,
    ) -> None:
        self.service, self.modele, self.audit = service, modele, audit
        self.gestes, self.brouillons, self.files = gestes, brouillons, files

    async def exiger(
        self,
        request: Request,
        session: AsyncSession,
        principal: Principal,
        geste: str,
        objet_id: UUID,
        titre: str,
        corps: BaseModel | None = None,
    ) -> None:
        """À appeler avant de mettre en ligne, une fois la saisie vérifiée et avant de rien changer.
        La personne publie seule : rien ne se passe. Sinon sa demande est gardée (elle remplace la
        précédente) et `AccordDemande` arrête la route."""
        if principal.publie_seul(self.gestes[geste].genre):
            return
        # Ce que la route a pu charger ou changer ne doit pas partir avec la demande.
        await session.rollback()
        m = self.modele
        demande = await session.scalar(
            select(m)
            .where(m.geste == geste, m.objet_id == objet_id, m.etat == EN_ATTENTE)
            .with_for_update()
        )
        if demande is not None and demande.auteur_id != principal.id:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                "Un autre membre de l'équipe a déjà envoyé une demande : elle attend la direction",
            )
        nouvelle = demande is None
        if demande is None:
            demande = m(
                genre=self.gestes[geste].genre,
                geste=geste,
                objet_id=objet_id,
                auteur_id=principal.id,
                etat=EN_ATTENTE,
            )
            session.add(demande)
        demande.titre = titre[:200]
        demande.corps = corps.model_dump(mode="json") if corps else {}
        demande.cree_le = datetime.now(UTC)
        await session.flush()
        self._tracer(session, principal, "publication.demandee", demande)
        identifiant = demande.id
        await session.commit()
        if nouvelle:
            texte = f"À approuver : {titre[:200]} ({self.gestes[geste].nom})."
            await prevenir_direction(request, self.service, texte)
        raise AccordDemande(identifiant)

    def _tracer(
        self, session: AsyncSession, principal: Principal, action: str, demande: Any
    ) -> None:
        journaliser(
            session,
            self.audit,
            action=action,
            acteur_id=principal.id,
            objet_type="demande_publication",
            objet_id=demande.id,
            details={"geste": demande.geste, "objet": str(demande.objet_id)},
        )

    def _vue(self, d: Any, apercu: Apercu | None) -> Demande:
        return Demande(
            id=d.id,
            genre=d.genre,
            nom=self.gestes[d.geste].nom if d.geste in self.gestes else d.geste,
            titre=d.titre,
            auteur_id=d.auteur_id,
            cree_le=d.cree_le,
            etat=d.etat,
            motif=d.motif,
            decide_le=d.decide_le,
            chemin=apercu.chemin if apercu else "",
            version=max(d.cree_le, apercu.version or d.cree_le) if apercu else None,
            lignes=apercu.lignes if apercu else [],
        )

    async def _tableau(
        self,
        request: Request,
        _: Principal = Depends(direction),
        session: AsyncSession = Depends(session_db),
    ) -> Tableau:
        m = self.modele
        attente = []
        for d in list(
            await session.scalars(
                select(m).where(m.etat == EN_ATTENTE).order_by(m.cree_le, m.id).limit(200)
            )
        ):
            apercu = await self.gestes[d.geste].apercu(session, d)
            if apercu is not None:  # supprimé entre-temps : plus rien à décider
                attente.append(self._vue(d, apercu))
        return Tableau(
            a_approuver=attente,
            brouillons=list(await self.brouillons(session, request)),
            files=[f for f in await self.files(session, request) if f.nombre],
        )

    async def _miennes(
        self,
        principal: Principal = Depends(principal_requis),
        session: AsyncSession = Depends(session_db),
    ) -> list[Demande]:
        m = self.modele
        lignes = await session.scalars(
            select(m)
            .where(m.auteur_id == principal.id, m.etat != ANNULEE)
            .order_by(m.cree_le.desc())
            .limit(30)
        )
        return [self._vue(d, await self.gestes[d.geste].apercu(session, d)) for d in list(lignes)]

    async def _trouver(self, session: AsyncSession, demande_id: UUID) -> Any:
        demande = await session.get(self.modele, demande_id, with_for_update=True)
        if demande is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Demande introuvable")
        return demande

    async def _decider(
        self,
        demande_id: UUID,
        decision: Decision,
        request: Request,
        principal: Principal = Depends(direction),
        session: AsyncSession = Depends(session_db),
    ) -> Demande:
        demande = await self._trouver(session, demande_id)
        if demande.etat != EN_ATTENTE:
            raise HTTPException(status.HTTP_409_CONFLICT, "Cette demande a déjà été traitée")
        motif = decision.motif.strip()
        if not decision.accepte and not motif:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT, "Dites ce qui est à revoir, en quelques mots"
            )
        geste = self.gestes[demande.geste]
        apercu = await geste.apercu(session, demande)
        if decision.accepte:
            if apercu is None:
                raise HTTPException(status.HTTP_409_CONFLICT, "Ce contenu n'existe plus")
            lue = decision.version or demande.cree_le
            if demande.cree_le > lue or (apercu.version and apercu.version > lue):
                raise HTTPException(status.HTTP_409_CONFLICT, A_CHANGE)
        demande.etat = APPROUVEE if decision.accepte else RENVOYEE
        demande.motif = motif
        demande.decide_le, demande.decide_par = datetime.now(UTC), principal.id
        action = "publication.approuvee" if decision.accepte else "publication.renvoyee"
        self._tracer(session, principal, action, demande)
        vue = self._vue(demande, apercu)
        auteur, titre = demande.auteur_id, demande.titre
        if decision.accepte:
            # Au nom de l'auteur, pour cette fois seulement. La route valide le tout d'un bloc : si
            # elle refuse (une date passée…), la demande reste en attente.
            au_nom_de = replace(
                principal, id=auteur, nom="", telephone="", publie=frozenset({demande.genre})
            )
            # Sans l'adresse de la direction : le journal la donnerait à l'auteur.
            anonyme = Request({**request.scope, "client": None})
            await geste.rejouer(anonyme, session, au_nom_de, demande)
        await session.commit()
        suite = "est en ligne." if decision.accepte else f"est à revoir : {motif}"
        await _ecrire(
            request,
            "/interne/v1/telegram/messages",
            {
                "source": self.service,
                "messages": [{"compte_id": str(auteur), "texte": f"« {titre} » {suite}"}],
            },
        )
        return vue

    async def _annuler(
        self,
        demande_id: UUID,
        principal: Principal = Depends(principal_requis),
        session: AsyncSession = Depends(session_db),
    ) -> None:
        demande = await self._trouver(session, demande_id)
        if demande.auteur_id != principal.id:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Demande introuvable")
        if demande.etat != EN_ATTENTE:
            raise HTTPException(status.HTTP_409_CONFLICT, "Cette demande a déjà été traitée")
        demande.etat, demande.decide_le = ANNULEE, datetime.now(UTC)
        self._tracer(session, principal, "publication.annulee", demande)
        await session.commit()

    def routeur(self) -> APIRouter:
        r = APIRouter(prefix="/api/v1/accords", tags=["accords de publication"])
        r.get("", summary="Ce qui attend la direction, et les brouillons")(self._tableau)
        r.get("/miennes", summary="Mes demandes et leur réponse")(self._miennes)
        r.post("/{demande_id}/decision", summary="Mettre en ligne, ou renvoyer")(self._decider)
        r.delete(
            "/{demande_id}",
            status_code=status.HTTP_204_NO_CONTENT,
            summary="Reprendre ma demande",
        )(self._annuler)
        return r


async def premiers_auteurs(
    session: AsyncSession, audit: Any, objet_type: str, objets: Sequence[UUID]
) -> dict[UUID, UUID]:
    """Qui a créé chaque objet, d'après le journal : la première personne à y avoir touché."""
    if not objets:
        return {}
    lignes = await session.execute(
        select(audit.objet_id, audit.acteur_id)
        .where(
            audit.objet_type == objet_type,
            audit.objet_id.in_([str(o) for o in objets]),
            audit.acteur_id.is_not(None),
        )
        .ext(distinct_on(audit.objet_id))
        .order_by(audit.objet_id, audit.cree_le, audit.id)
    )
    return {UUID(objet): acteur for objet, acteur in lignes.all()}
