"""Projets du studio : l'offre, l'accord de la structure, le calendrier de publications, le
bilan du mois. La structure répond depuis son lien."""

from uuid import UUID

from fastapi import APIRouter, Depends, Path, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from prestations import studio_projets as studio
from prestations.models import Demande, ProjetStudio
from prestations.routes import CLE, GESTION, adresse_ip, parametres
from prestations.schemas import (
    DecisionPublication,
    EnvoiAccords,
    LienSecret,
    ModificationProjet,
    NouveauProjet,
    ProjetEquipe,
    ProjetResume,
    ProjetVue,
    ReponseOffre,
    SaisieBilan,
    SaisiePublication,
)
from socle.db import session_db
from socle.limites import LimiteDebit
from socle.security import Principal

routeur = APIRouter(prefix="/api/v1", tags=["studio"])
PROJETS = "/admin/studio/projets"
PROJET = PROJETS + "/{reference}"
MOIS = Path(pattern=r"^\d{4}-(0[1-9]|1[0-2])$", examples=["2026-11"])
LIMITE = Depends(LimiteDebit("projet-studio", nombre=120, secondes=600))


async def _vue(session: AsyncSession, reference: str) -> ProjetEquipe:
    p = await studio.projet(session, reference)
    numero = await session.scalar(select(Demande.numero).where(Demande.id == p.demande_id))
    return ProjetEquipe(
        **studio.vue(p).model_dump(),
        telephone=p.telephone,
        demande_reference=f"DE-{numero}" if numero else None,
    )


@routeur.get(PROJETS, summary="Les projets, les plus récents d'abord")
async def lister(
    _: Principal = Depends(GESTION), session: AsyncSession = Depends(session_db)
) -> list[ProjetResume]:
    projets = await session.scalars(
        studio.requete().order_by(ProjetStudio.numero.desc()).limit(200)
    )
    return [studio.resume(p) for p in projets]


@routeur.post(PROJETS, status_code=status.HTTP_201_CREATED, summary="Écrire l'offre d'une demande")
async def creer(
    donnees: NouveauProjet,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> ProjetEquipe:
    p = await studio.creer(session, donnees)
    studio.tracer(session, "cree", p, principal.id, adresse_ip(request), montant=p.montant)
    reference = p.reference
    await session.commit()
    return await _vue(session, reference)


@routeur.get(PROJET, summary="Un projet")
async def detail(
    reference: str,
    _: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> ProjetEquipe:
    return await _vue(session, reference)


@routeur.patch(PROJET, summary="Modifier l'offre, tant qu'elle n'est pas acceptée")
async def modifier(
    reference: str,
    donnees: ModificationProjet,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> ProjetEquipe:
    p = await studio.projet(session, reference, verrou=True)
    champs = studio.modifier(p, donnees)
    studio.tracer(session, "modifie", p, principal.id, adresse_ip(request), champs=champs)
    await session.commit()
    return await _vue(session, reference)


@routeur.post(f"{PROJET}/envoi", summary="Envoyer l'offre (ou le lien du projet) à la structure")
async def envoyer(
    reference: str,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> LienSecret:
    p = await studio.projet(session, reference, verrou=True)
    lien = studio.envoyer(session, parametres(request), p)
    studio.tracer(session, "lien", p, principal.id, adresse_ip(request), sms=lien.sms_envoye)
    await session.commit()
    return lien


@routeur.post(f"{PROJET}/fin", summary="Le projet est terminé")
async def terminer(
    reference: str,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> ProjetEquipe:
    p = await studio.projet(session, reference, verrou=True)
    studio.terminer(p)
    studio.tracer(session, "termine", p, principal.id, adresse_ip(request))
    await session.commit()
    return await _vue(session, reference)


@routeur.post(
    f"{PROJET}/publications",
    status_code=status.HTTP_201_CREATED,
    summary="Proposer une publication",
)
async def proposer(
    reference: str,
    donnees: SaisiePublication,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> ProjetEquipe:
    p = await studio.projet(session, reference, verrou=True)
    studio.ajouter(session, p, donnees)
    studio.tracer(
        session, "publication_proposee", p, principal.id, adresse_ip(request), canal=donnees.canal
    )
    await session.commit()
    return await _vue(session, reference)


@routeur.put(f"{PROJET}/publications/{{identifiant}}", summary="Retoucher : l'accord se redemande")
async def retoucher(
    reference: str,
    identifiant: UUID,
    donnees: SaisiePublication,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> ProjetEquipe:
    p = await studio.projet(session, reference, verrou=True)
    studio.retoucher(p, studio.publication(p, identifiant), donnees)
    studio.tracer(
        session, "publication_retouchee", p, principal.id, adresse_ip(request),
        publication=str(identifiant),
    )  # fmt: skip
    await session.commit()
    return await _vue(session, reference)


@routeur.delete(f"{PROJET}/publications/{{identifiant}}", summary="Retirer du calendrier")
async def retirer(
    reference: str,
    identifiant: UUID,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> ProjetEquipe:
    p = await studio.projet(session, reference, verrou=True)
    await studio.retirer(session, p, studio.publication(p, identifiant))
    studio.tracer(
        session, "publication_retiree", p, principal.id, adresse_ip(request),
        publication=str(identifiant),
    )  # fmt: skip
    await session.commit()
    return await _vue(session, reference)


@routeur.post(f"{PROJET}/publications/{{identifiant}}/publiee", summary="C'est publié")
async def publier(
    reference: str,
    identifiant: UUID,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> ProjetEquipe:
    p = await studio.projet(session, reference, verrou=True)
    studio.publier(p, studio.publication(p, identifiant))
    studio.tracer(
        session, "publication_faite", p, principal.id, adresse_ip(request),
        publication=str(identifiant),
    )  # fmt: skip
    await session.commit()
    return await _vue(session, reference)


@routeur.post(f"{PROJET}/accords", summary="Demander l'accord sur les publications proposées")
async def demander_les_accords(
    reference: str,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> EnvoiAccords:
    p = await studio.projet(session, reference, verrou=True)
    envoi = studio.demander_les_accords(session, parametres(request), p)
    studio.tracer(
        session, "accords_demandes", p, principal.id, adresse_ip(request), nombre=envoi.nombre
    )
    await session.commit()
    return envoi


@routeur.put(f"{PROJET}/bilans/{{mois}}", summary="Le bilan d'un mois")
async def noter_bilan(
    reference: str,
    donnees: SaisieBilan,
    request: Request,
    mois: str = MOIS,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> ProjetEquipe:
    p = await studio.projet(session, reference, verrou=True)
    await studio.noter_bilan(session, p, mois, donnees)
    studio.tracer(session, "bilan", p, principal.id, adresse_ip(request), mois=mois)
    await session.commit()
    return await _vue(session, reference)


# --- La structure, depuis son lien ------------------------------------------------------------


@routeur.get("/projet/{reference}", summary="Mon projet", dependencies=[LIMITE])
async def lire(
    reference: str, cle: str | None = CLE, session: AsyncSession = Depends(session_db)
) -> ProjetVue:
    return studio.vue(await studio.pour_la_structure(session, reference, cle))


@routeur.post(
    "/projet/{reference}/reponse", summary="Accepter ou refuser l'offre", dependencies=[LIMITE]
)
async def repondre(
    reference: str,
    donnees: ReponseOffre,
    request: Request,
    cle: str | None = CLE,
    session: AsyncSession = Depends(session_db),
) -> ProjetVue:
    p = await studio.pour_la_structure(session, reference, cle, verrou=True)
    await studio.repondre(session, parametres(request), p, donnees)
    studio.tracer(
        session, "reponse", p, None, adresse_ip(request), par=p.reponse_par, montant=p.montant
    )
    await session.commit()
    return studio.vue(await studio.projet(session, reference))


@routeur.post(
    "/projet/{reference}/publications/{identifiant}/decision",
    summary="Donner mon accord sur une publication, ou demander à la revoir",
    dependencies=[LIMITE],
)
async def decider(
    reference: str,
    identifiant: UUID,
    donnees: DecisionPublication,
    request: Request,
    cle: str | None = CLE,
    session: AsyncSession = Depends(session_db),
) -> ProjetVue:
    p = await studio.pour_la_structure(session, reference, cle, verrou=True)
    studio.decider(session, parametres(request), p, studio.publication(p, identifiant), donnees)
    studio.tracer(
        session, "publication_decidee", p, None, adresse_ip(request),
        publication=str(identifiant), valide=donnees.valide, par=donnees.nom.strip(),
    )  # fmt: skip
    await session.commit()
    return studio.vue(await studio.projet(session, reference))
