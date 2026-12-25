"""Factures : émettre celle d'un contrat, ou facturer et envoyer tout le mois ; noter les
paiements ; annuler avec un motif."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Path, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from prestations import acces, factures, releves
from prestations.routes import GESTION, adresse_ip, parametres
from prestations.schemas import (
    Annulation,
    EnvoiDuMois,
    EnvoiFacture,
    FacturesImpayees,
    FactureVue,
    NouveauPaiement,
)
from socle.db import session_db
from socle.security import Principal

routeur = APIRouter(prefix="/api/v1/admin", tags=["factures"])
MOIS = Path(pattern=r"^\d{4}-(0[1-9]|1[0-2])$", examples=["2026-11"])


@routeur.get("/factures/impayees", summary="Ce que les structures nous doivent encore")
async def impayees(
    _: Principal = Depends(GESTION), session: AsyncSession = Depends(session_db)
) -> FacturesImpayees:
    vues = [factures.vue(f) for f in await factures.impayees(session)]
    return FacturesImpayees(
        factures=vues,
        reste=sum(f.reste for f in vues),
        en_retard=sum(f.reste for f in vues if f.etat == "en_retard"),
    )


@routeur.post(
    "/contrats/{reference}/factures/{mois}",
    status_code=status.HTTP_201_CREATED,
    summary="Émettre la facture d'un mois fini",
)
async def emettre(
    reference: str,
    request: Request,
    mois: str = MOIS,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> FactureVue:
    facture = await factures.emettre(
        session,
        parametres(request),
        await acces.contrat(session, reference),
        mois,
        acteur_id=principal.id,
        adresse_ip=adresse_ip(request),
    )
    vue = factures.vue(facture)
    await session.commit()
    return vue


@routeur.post("/releves/{mois}/envoi", summary="Facturer le mois et l'envoyer à chaque structure")
async def envoyer_le_mois(
    request: Request,
    mois: str = MOIS,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> EnvoiDuMois:
    """Chaque contrat à son tour : un prix manquant n'empêche pas les autres. Ce qui a déjà été
    envoyé ne repart pas."""
    envois: list[EnvoiFacture] = []
    refus: list[str] = []
    deja = 0
    for ligne in (await releves.synthese(session, mois)).contrats:
        if ligne.facture is not None and ligne.facture.envoyee_le is not None:
            deja += 1
            continue
        if ligne.facture is None and not ligne.chiffre and not ligne.prix_manquants:
            continue
        try:
            facture = await factures.emettre(
                session,
                parametres(request),
                await acces.contrat(session, ligne.reference),
                mois,
                acteur_id=principal.id,
                adresse_ip=adresse_ip(request),
            )
        except HTTPException as exc:
            refus.append(f"{ligne.structure} ({ligne.reference}) : {exc.detail}")
            continue
        envois.append(
            await factures.envoyer(
                session,
                parametres(request),
                facture,
                acteur_id=principal.id,
                adresse_ip=adresse_ip(request),
            )
        )
        await session.commit()
    return EnvoiDuMois(envois=envois, deja_envoyees=deja, refus=refus)


@routeur.get("/factures/{reference}.pdf", summary="La facture en PDF")
async def en_pdf(
    reference: str,
    request: Request,
    _: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> Response:
    facture = await factures.par_reference(session, reference)
    return reponse_pdf(
        await factures.en_pdf(session, parametres(request), facture), facture.reference
    )


def reponse_pdf(contenu: bytes, reference: str) -> Response:
    return Response(
        content=contenu,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="facture-{reference}.pdf"'},
    )


async def _relue(session: AsyncSession, reference: str) -> FactureVue:
    return factures.vue(await factures.par_reference(session, reference))


@routeur.get("/factures/{reference}", summary="Une facture et ses paiements")
async def detail(
    reference: str,
    _: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> FactureVue:
    return await _relue(session, reference)


@routeur.post("/factures/{reference}/envoi", summary="Envoyer (ou renvoyer) la facture par lien")
async def envoyer(
    reference: str,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> EnvoiFacture:
    envoi = await factures.envoyer(
        session,
        parametres(request),
        await factures.par_reference(session, reference, verrou=True),
        acteur_id=principal.id,
        adresse_ip=adresse_ip(request),
    )
    await session.commit()
    return envoi


@routeur.post(
    "/factures/{reference}/paiements",
    status_code=status.HTTP_201_CREATED,
    summary="Noter un paiement reçu, entier ou en partie",
)
async def noter_paiement(
    reference: str,
    donnees: NouveauPaiement,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> FactureVue:
    facture = await factures.par_reference(session, reference, verrou=True)
    await factures.noter_paiement(
        session, facture, donnees, acteur_id=principal.id, adresse_ip=adresse_ip(request)
    )
    await session.commit()
    return await _relue(session, reference)


@routeur.post(
    "/factures/{reference}/paiements/{paiement_id}/annulation", summary="Paiement noté par erreur"
)
async def annuler_paiement(
    reference: str,
    paiement_id: UUID,
    donnees: Annulation,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> FactureVue:
    facture = await factures.par_reference(session, reference, verrou=True)
    await factures.annuler_paiement(
        session,
        facture,
        paiement_id,
        donnees.motif,
        acteur_id=principal.id,
        adresse_ip=adresse_ip(request),
    )
    await session.commit()
    return await _relue(session, reference)


@routeur.post("/factures/{reference}/annulation", summary="Annuler une facture (son numéro reste)")
async def annuler(
    reference: str,
    donnees: Annulation,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> FactureVue:
    facture = await factures.par_reference(session, reference, verrou=True)
    factures.annuler(
        session, facture, donnees.motif, acteur_id=principal.id, adresse_ip=adresse_ip(request)
    )
    await session.commit()
    return await _relue(session, reference)
