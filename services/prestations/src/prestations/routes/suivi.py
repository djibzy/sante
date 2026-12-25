"""Les pages ouvertes par un lien secret : la structure suit son linge et ses factures, le
partenaire voit le linge confié et dit quand il est prêt."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from prestations import factures, messagerie, operations, suivi
from prestations.routes import CLE, adresse_ip, parametres
from prestations.routes.factures import reponse_pdf
from prestations.schemas import EspacePartenaire, FactureStructure, Suivi
from socle.db import session_db
from socle.limites import LimiteDebit

routeur = APIRouter(
    prefix="/api/v1",
    tags=["liens secrets"],
    # Essais de clés devinées : par adresse IP.
    dependencies=[Depends(LimiteDebit("liens", nombre=120, secondes=600))],
)


@routeur.get("/contrat/{reference}/suivi", summary="Mes collectes et mes factures")
async def de_la_structure(
    reference: str, cle: str | None = CLE, session: AsyncSession = Depends(session_db)
) -> Suivi:
    contrat = await messagerie.pour_la_structure(session, reference, cle)
    return await suivi.de_la_structure(session, contrat)


@routeur.get("/contrat/{reference}/factures/{facture}.pdf", summary="Une de mes factures")
async def facture_du_contrat(
    reference: str,
    facture: str,
    request: Request,
    cle: str | None = CLE,
    session: AsyncSession = Depends(session_db),
) -> Response:
    contrat = await messagerie.pour_la_structure(session, reference, cle)
    trouvee = await factures.par_reference(session, facture)
    if trouvee.contrat_id != contrat.id or trouvee.annulee_le is not None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Facture introuvable")
    return reponse_pdf(
        await factures.en_pdf(session, parametres(request), trouvee), trouvee.reference
    )


@routeur.get("/facture/{reference}.pdf", summary="La facture reçue par lien, en PDF")
async def facture_en_pdf(
    reference: str,
    request: Request,
    cle: str | None = CLE,
    session: AsyncSession = Depends(session_db),
) -> Response:
    facture = await factures.pour_la_structure(session, reference, cle)
    return reponse_pdf(
        await factures.en_pdf(session, parametres(request), facture), facture.reference
    )


@routeur.get("/facture/{reference}", summary="La facture reçue par lien")
async def facture(
    reference: str, cle: str | None = CLE, session: AsyncSession = Depends(session_db)
) -> FactureStructure:
    return factures.vue_structure(await factures.pour_la_structure(session, reference, cle))


@routeur.get("/partenaire/{identifiant}", summary="Le linge confié, et ce qui est dû")
async def du_partenaire(
    identifiant: UUID, cle: str | None = CLE, session: AsyncSession = Depends(session_db)
) -> EspacePartenaire:
    partenaire = await suivi.partenaire_du_lien(session, identifiant, cle)
    return await suivi.du_partenaire(session, partenaire)


@routeur.post("/partenaire/{identifiant}/collectes/{reference}/prete", summary="Ce linge est prêt")
async def linge_pret(
    identifiant: UUID,
    reference: str,
    request: Request,
    cle: str | None = CLE,
    session: AsyncSession = Depends(session_db),
) -> EspacePartenaire:
    partenaire = await suivi.partenaire_du_lien(session, identifiant, cle)
    await operations.marquer_prete(
        session, None, reference, adresse_ip(request), partenaire_id=partenaire.id
    )
    return await suivi.du_partenaire(session, partenaire)
