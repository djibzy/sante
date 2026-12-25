"""La Bibliothèque : les textes publiés de la campagne et leurs fichiers, rangés par chaîne
(YASAL, puis chaque partenaire qui publie), à lire, copier et télécharger sans prendre de mission.

Seul ce qui est validé y entre ; un partenaire y voit aussi ce que sa chaîne attend de faire
valider. Celui qui a déposé un texte le retire ; le propriétaire peut tout retirer, et remettre.
Un texte retiré n'est plus remis à personne ; les preuves déjà reçues restent comptées.
"""

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from campagnes import acces, diffusion, horloge, vues
from campagnes.acces import Contexte
from campagnes.models import Campagne, Contenu, Fichier, Structure
from campagnes.referentiel import COORDINATION, PILOTAGE, Cycle, Role
from campagnes.routes import PROPRIETAIRE_SEUL, campagnes_nommees, conflit, introuvable
from campagnes.routes.fichiers import remis
from socle.db import session_db

routeur = APIRouter(prefix="/api/v1", tags=["bibliothèque"])
TOUS = acces.exiger(*Role)
CHAINE_YASAL = "YASAL"
# Une page de téléphone : les textes les plus récents de chaque campagne.
PAR_CAMPAGNE = 200


def peut_retirer(ctx: Contexte, contenu: Contenu) -> bool:
    if ctx.role == Role.PROPRIETAIRE:
        return True
    return contenu.depose_par == ctx.compte_id and ctx.role in (*PILOTAGE, Role.PARTENAIRE)


def _ordre_des_chaines(chaine: dict[str, Any]) -> tuple[bool, str]:
    return chaine["id"] is not None, str(chaine["nom"])


async def _campagnes(session: AsyncSession, ctx: Contexte, reference: str | None) -> list[Campagne]:
    if reference:
        return [await acces.campagne(session, ctx, reference)]
    if ctx.toutes_campagnes or ctx.role == Role.PROPRIETAIRE:
        return list(
            await session.scalars(
                select(Campagne)
                .where(Campagne.cycle != Cycle.ARCHIVEE)
                .order_by(Campagne.numero.desc())
                .limit(20)
            )
        )
    return await campagnes_nommees(session, ctx)


@routeur.get("/bibliotheque", summary="Les textes et fichiers publiés, rangés par chaîne")
async def bibliotheque(
    campagne: Annotated[str | None, Query(max_length=20)] = None,
    ctx: Contexte = Depends(TOUS),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    resultat = []
    for ca in await _campagnes(session, ctx, campagne):
        if ctx.role == Role.BENEVOLE and ca.cycle == Cycle.BROUILLON:
            continue
        en_attente = (await diffusion.lire(session, [ca])).en_attente
        contenus = [
            c
            for c in await session.scalars(
                select(Contenu)
                .where(Contenu.campagne_id == ca.id, Contenu.retire_le.is_(None))
                .order_by(Contenu.approuve_le.desc().nulls_last(), Contenu.id.desc())
                .limit(PAR_CAMPAGNE)
            )
            if (
                vues.contenu_approuve(c, ca)
                # Programmé pour plus tard : la coordination seule le voit avant l'heure.
                and (c.id not in en_attente or ctx.role in COORDINATION)
            )
            or (
                ctx.role == Role.PARTENAIRE
                and c.structure_id is not None
                and c.structure_id == ctx.structure_id
            )
        ]
        ids = [c.id for c in contenus]
        fichiers: dict[UUID, list[dict[str, Any]]] = {}
        if ids:
            par_id = {c.id: c for c in contenus}
            for f in await session.scalars(
                select(Fichier)
                .where(Fichier.contenu_id.in_(ids), Fichier.miniature_de.is_(None))
                .order_by(Fichier.id)
            ):
                assert f.contenu_id is not None
                if remis(ctx, f, par_id[f.contenu_id], ca, en_attente):
                    fichiers.setdefault(f.contenu_id, []).append(
                        vues.fichier(f, par_id[f.contenu_id], equipe=False)
                    )
        noms = {
            s.id: s.nom
            for s in await session.scalars(
                select(Structure).where(
                    Structure.id.in_({c.structure_id for c in contenus if c.structure_id})
                )
            )
        }
        elements = [
            vues.element_bibliotheque(
                c,
                ca,
                noms.get(c.structure_id, "") if c.structure_id else CHAINE_YASAL,
                fichiers.get(c.id, []),
                peut_retirer=peut_retirer(ctx, c),
            )
            for c in contenus
        ]
        chaines: dict[str, dict[str, Any]] = {}
        for e in elements:
            cle = str(e["chaine_id"] or "")
            chaines.setdefault(cle, {"id": e["chaine_id"], "nom": e["chaine"], "elements": []})[
                "elements"
            ].append(e)
        rangees: list[dict[str, Any]] = sorted(chaines.values(), key=_ordre_des_chaines)
        resultat.append(
            {
                "reference": ca.reference,
                "nom": ca.nom,
                "identite": vues.identite(ca),
                # YASAL d'abord, puis les partenaires par ordre alphabétique.
                "chaines": rangees,
            }
        )
    return {"campagnes": resultat, "equipe": ctx.role in COORDINATION}


async def _contenu(session: AsyncSession, ctx: Contexte, contenu_id: UUID) -> Contenu:
    contenu = await session.get(Contenu, contenu_id, with_for_update=True)
    if contenu is None or not ctx.couvre(contenu.campagne_id):
        raise introuvable("Contenu inconnu")
    return contenu


@routeur.post("/contenus/{contenu_id}/retrait", summary="Retirer un texte de la Bibliothèque")
async def retirer(
    contenu_id: UUID,
    request: Request,
    ctx: Contexte = Depends(TOUS),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    contenu = await _contenu(session, ctx, contenu_id)
    if not peut_retirer(ctx, contenu):
        # Ni son auteur, ni le propriétaire : rien à retirer, sans dire pourquoi.
        raise introuvable("Contenu inconnu")
    campagne = await acces.campagne_par_id(session, ctx, contenu.campagne_id)
    acces.evaluable(campagne)
    if contenu.retire_le is not None:
        raise conflit("Ce texte est déjà retiré.")
    contenu.retire_le, contenu.retire_par = horloge.maintenant(), ctx.compte_id
    contenu.revision += 1
    acces.tracer(
        session, ctx, request, "contenu.retire", "contenu", contenu.id,
        {"campagne": campagne.reference},
    )  # fmt: skip
    await session.commit()
    return vues.contenu(contenu, campagne)


@routeur.post("/contenus/{contenu_id}/remise", summary="Remettre un texte dans la Bibliothèque")
async def remettre(
    contenu_id: UUID,
    request: Request,
    ctx: Contexte = Depends(PROPRIETAIRE_SEUL),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    contenu = await _contenu(session, ctx, contenu_id)
    campagne = await acces.campagne_par_id(session, ctx, contenu.campagne_id)
    acces.evaluable(campagne)
    if contenu.retire_le is None:
        raise conflit("Ce texte n'est pas retiré.")
    contenu.retire_le = contenu.retire_par = None
    contenu.revision += 1
    acces.tracer(
        session, ctx, request, "contenu.remis", "contenu", contenu.id,
        {"campagne": campagne.reference},
    )  # fmt: skip
    await session.commit()
    return vues.contenu(contenu, campagne)
