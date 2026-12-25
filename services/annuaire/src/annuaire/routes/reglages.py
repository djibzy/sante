"""Ce que la gestion règle à l'écran : les fêtes dont la date change, et les voix en bambara."""

from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from annuaire import feries, horloge
from annuaire.models import JourFerie, Voix
from annuaire.routes import GESTION, introuvable, tracer
from annuaire.schemas import CodeService, Ferie, SaisieFerie
from socle.db import session_db
from socle.security import Principal

routeur = APIRouter(prefix="/api/v1/equipe", tags=["réglages"])
POIDS_MAX = 1024 * 1024  # environ une minute : un mot n'en demande pas plus


@routeur.get("/feries", summary="Les jours fériés à venir")
async def lister_feries(
    _: Principal = Depends(GESTION), session: AsyncSession = Depends(session_db)
) -> list[Ferie]:
    aujourdhui = horloge.maintenant().date()
    saisis = await session.scalars(select(JourFerie).where(JourFerie.jour >= aujourdhui))
    jours = {f.jour: Ferie(id=f.id, jour=f.jour, nom=f.nom) for f in saisis}
    for annee in (aujourdhui.year, aujourdhui.year + 1):
        for jour, nom in feries.fixes(annee).items():
            if jour >= aujourdhui:
                jours.setdefault(jour, Ferie(id=None, jour=jour, nom=nom))
    return [jours[jour] for jour in sorted(jours)]


@routeur.post("/feries", status_code=status.HTTP_201_CREATED, summary="Ajouter une fête")
async def ajouter_ferie(
    saisie: SaisieFerie,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> Ferie:
    pris = await session.scalar(select(JourFerie.nom).where(JourFerie.jour == saisie.jour))
    pris = pris or feries.fixes(saisie.jour.year).get(saisie.jour)
    if pris:
        raise HTTPException(status.HTTP_409_CONFLICT, f"Ce jour est déjà férié : {pris}")
    ferie = JourFerie(jour=saisie.jour, nom=saisie.nom)
    session.add(ferie)
    await session.flush()
    tracer(session, principal, "ferie.ajoute", "ferie", ferie.id, jour=str(ferie.jour))
    await session.commit()
    return Ferie(id=ferie.id, jour=ferie.jour, nom=ferie.nom)


@routeur.delete(
    "/feries/{ferie_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Retirer une fête saisie"
)
async def retirer_ferie(
    ferie_id: UUID,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> None:
    ferie = await session.get(JourFerie, ferie_id)
    if ferie is None:
        raise introuvable("Jour férié")
    tracer(session, principal, "ferie.retire", "ferie", ferie.id, jour=str(ferie.jour))
    await session.delete(ferie)
    await session.commit()


def type_du_son(contenu: bytes) -> str:
    """Reconnu à ses premiers octets, jamais à son nom."""
    if contenu[:3] == b"ID3" or (len(contenu) > 2 and contenu[0] == 0xFF and contenu[1] >= 0xE0):
        return "audio/mpeg"
    if contenu[4:8] == b"ftyp":
        return "audio/mp4"
    if contenu[:4] == b"OggS":
        return "audio/ogg"
    raise HTTPException(
        status.HTTP_422_UNPROCESSABLE_CONTENT,
        "Envoyez un enregistrement MP3, M4A ou OGG (message vocal WhatsApp)",
    )


@routeur.put(
    "/voix/{service}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Enregistrer le nom d'un besoin en bambara",
)
async def enregistrer_voix(
    service: CodeService,
    fichier: UploadFile = File(...),
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> None:
    contenu = await fichier.read(POIDS_MAX + 1)
    if len(contenu) > POIDS_MAX:
        raise HTTPException(
            status.HTTP_413_CONTENT_TOO_LARGE, "Enregistrement trop long : 1 Mo au plus"
        )
    type_mime = type_du_son(contenu)
    son = await session.scalar(select(Voix).where(Voix.service == service).with_for_update())
    if son is None:
        session.add(Voix(service=service, type_mime=type_mime, contenu=contenu))
    else:
        son.type_mime, son.contenu = type_mime, contenu
    tracer(session, principal, "voix.enregistree", "voix", service)
    await session.commit()


@routeur.delete(
    "/voix/{service}", status_code=status.HTTP_204_NO_CONTENT, summary="Retirer un enregistrement"
)
async def retirer_voix(
    service: CodeService,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> None:
    son = await session.scalar(select(Voix).where(Voix.service == service))
    if son is None:
        raise introuvable("Enregistrement")
    tracer(session, principal, "voix.retiree", "voix", service)
    await session.delete(son)
    await session.commit()
