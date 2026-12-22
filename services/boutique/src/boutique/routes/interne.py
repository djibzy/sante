"""Routes entre services, jamais appelées par un navigateur : Caddy ferme `/interne/*`, et la clé
partagée est exigée dans l'en-tête `X-Cle-Service`. Sans clé réglée, tout est refusé."""

import hmac
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Path, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from boutique.atelier.etats import MotifStock
from boutique.atelier.stock import est_en_stock
from boutique.config import ParametresBoutique
from boutique.models import JournalAudit, MouvementStock, Produit, Variante
from socle.audit import journaliser
from socle.db import session_db


def service_reconnu(request: Request, x_cle_service: str = Header(default="")) -> None:
    parametres: ParametresBoutique = request.app.state.parametres
    attendue = parametres.cle_services.get_secret_value()
    if not attendue or not hmac.compare_digest(x_cle_service.encode(), attendue.encode()):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Service non reconnu")


routeur = APIRouter(
    prefix="/interne/v1",
    tags=["entre services"],
    include_in_schema=False,
    dependencies=[Depends(service_reconnu)],
)


class ArticleVendu(BaseModel):
    produit_id: UUID
    variante_id: UUID | None = None
    quantite: int = Field(ge=1, le=1000)


class VenteDuMarche(BaseModel):
    """Ce que la commande tient maintenant : une liste vide quand elle est annulée."""

    articles: list[ArticleVendu] = Field(max_length=100)


async def _suivis(session: AsyncSession, produits: set[UUID]) -> set[UUID]:
    """Ceux dont le stock est tenu : un article jamais compté ne passe pas « épuisé » parce que
    le marché en a vendu un."""
    lus = await session.scalars(
        select(Produit).where(
            Produit.id.in_(produits),
            select(MouvementStock.id).where(MouvementStock.produit_id == Produit.id).exists(),
        )
    )
    return {p.id for p in lus if est_en_stock(p)}


@routeur.put(
    "/ventes-marche/{reference}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Sortir du stock ce que le marché a vendu",
)
async def vente_du_marche(
    reference: Annotated[str, Path(pattern=r"^[A-Z0-9]{4,20}$")],
    vente: VenteDuMarche,
    session: AsyncSession = Depends(session_db),
) -> None:
    """Rejouable sans risque : on n'écrit que l'écart entre ce qui est tenu et ce qui est sorti."""
    await session.execute(select(func.pg_advisory_xact_lock(func.hashtext(reference))))
    sortis = {
        (produit, variante): -int(somme)
        for produit, variante, somme in await session.execute(
            select(
                MouvementStock.produit_id,
                MouvementStock.variante_id,
                func.sum(MouvementStock.quantite),
            )
            .where(MouvementStock.vente_marche == reference)
            .group_by(MouvementStock.produit_id, MouvementStock.variante_id)
        )
    }
    suivis = await _suivis(session, {a.produit_id for a in vente.articles})
    siennes = {
        (v.produit_id, v.id)
        for v in await session.scalars(select(Variante).where(Variante.produit_id.in_(suivis)))
    }
    avec_choix = {produit for produit, _ in siennes}
    voulus: dict[tuple[UUID, UUID | None], int] = {}
    for a in vente.articles:
        cle = (a.produit_id, a.variante_id)
        connu = cle in siennes if a.variante_id else a.produit_id not in avec_choix
        if a.produit_id in suivis and connu:
            voulus[cle] = voulus.get(cle, 0) + a.quantite
    ecarts = {
        cle: sortis.get(cle, 0) - voulus.get(cle, 0) for cle in sorted({*sortis, *voulus}, key=str)
    }
    for (produit_id, variante_id), ecart in ecarts.items():
        if ecart == 0:
            continue
        session.add(
            MouvementStock(
                produit_id=produit_id,
                variante_id=variante_id,
                quantite=ecart,
                motif=MotifStock.VENTE if ecart < 0 else MotifStock.ANNULATION,
                vente_marche=reference,
                note=f"Marché, commande {reference}" + ("" if ecart < 0 else " annulée"),
            )
        )
        journaliser(
            session,
            JournalAudit,
            action="stock.marche",
            acteur_id=None,
            objet_type="produit",
            objet_id=produit_id,
            details={"commande": reference, "quantite": ecart},
        )
    await session.commit()
