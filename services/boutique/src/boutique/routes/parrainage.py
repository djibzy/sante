"""Parrainage : le code personnel d'un compte et ses remerciements ; réglage du propriétaire."""

from datetime import date

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from boutique.commandes.tarifs import aujourd_hui
from boutique.equipe.autorisations import exiger_proprietaire
from boutique.models import CodePromo, JournalAudit
from boutique.promotions import parrainage
from boutique.promotions.service import utilisations
from socle.audit import journaliser
from socle.db import session_db
from socle.security import Principal, principal_requis

routeur = APIRouter(prefix="/api/v1", tags=["parrainage"])


class Remerciement(BaseModel):
    code: str
    pourcent: int
    fin: date | None


class MonParrainage(BaseModel):
    pourcent: int | None = Field(description="Réduction pour chacun ; vide : pas de parrainage")
    code: str | None = Field(description="Vide tant qu'aucune commande ne vous a été remise")
    commandes: int = Field(0, description="Commandes passées avec votre code")
    remerciements: list[Remerciement] = Field([], description="Codes gagnés, encore valables")


class ReglageParrainage(BaseModel):
    pourcent: int | None = Field(None, ge=1, le=50, description="Vide : pas de parrainage")


@routeur.get("/parrainage", summary="Mon code de parrainage et mes remerciements")
async def mon_parrainage(
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> MonParrainage:
    code = await parrainage.code_de(session, principal.id)
    await session.commit()  # le code vient peut-être d'être créé
    gagnes = await session.scalars(
        select(CodePromo)
        .where(
            CodePromo.client_id == principal.id,
            CodePromo.origine == parrainage.RECOMPENSE,
            CodePromo.est_actif,
            CodePromo.fin >= aujourd_hui(),
        )
        .order_by(CodePromo.fin)
    )
    return MonParrainage(
        pourcent=await parrainage.pourcent(session),
        code=code.code if code else None,
        commandes=await utilisations(session, code.code) if code else 0,
        remerciements=[
            Remerciement(code=c.code, pourcent=c.valeur, fin=c.fin)
            for c in list(gagnes)
            if await utilisations(session, c.code) == 0
        ],
    )


@routeur.get("/admin/reglages/parrainage", summary="Réduction du parrainage (propriétaire)")
async def lire(
    _: Principal = Depends(exiger_proprietaire), session: AsyncSession = Depends(session_db)
) -> ReglageParrainage:
    return ReglageParrainage(pourcent=await parrainage.pourcent(session))


@routeur.put(
    "/admin/reglages/parrainage", summary="Régler ou éteindre le parrainage (propriétaire)"
)
async def regler(
    donnees: ReglageParrainage,
    principal: Principal = Depends(exiger_proprietaire),
    session: AsyncSession = Depends(session_db),
) -> ReglageParrainage:
    avant = await parrainage.regler(session, donnees.pourcent)
    journaliser(
        session,
        JournalAudit,
        action="reglages.parrainage",
        acteur_id=principal.id,
        objet_type="boutique",
        details={"avant": avant, "apres": donnees.pourcent},
    )
    await session.commit()
    return donnees
