"""Les engagements du bénévole, hors missions : son attestation de participation et son avis en
fin de campagne. La coordination remet aussi l'attestation d'un bénévole qui n'a pas de compte.
"""

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from campagnes import acces, documents, engagements, identite
from campagnes.acces import Contexte
from campagnes.models import Campagne, Profil
from campagnes.routes import (
    BENEVOLE,
    COORDINATEUR,
    campagnes_nommees,
    classement,
    conflit,
    fiche_benevole,
    introuvable,
    parametres,
)
from campagnes.schemas import AvisEntree
from socle.db import session_db
from socle.limites import LimiteParCompte

routeur = APIRouter(prefix="/api/v1", tags=["engagements"])
LIMITE = Depends(LimiteParCompte("engagements", nombre=30, secondes=600))
PDF = "application/pdf"


async def _progression(
    session: AsyncSession, campagne: Campagne, profil: Profil, participation: dict[str, Any]
) -> dict[str, Any]:
    """La progression du bénévole vers son attestation, avec ses points dans la campagne et
    toutes campagnes réunies."""
    parts = await classement.participations(session, campagne, profil_id=profil.id)
    cumules = await classement.points_cumules(session, [profil.id])
    return engagements.progression(
        campagne, participation, parts[profil.id].points, cumules.get(profil.id, 0)
    )


async def _attestation(
    session: AsyncSession,
    ctx: Contexte,
    request: Request,
    campagne: Campagne,
    profil: Profil,
    *,
    par_la_coordination: bool = False,
) -> Response:
    """Le seuil de jours vaut pour tous ; l'ouverture des téléchargements ne retient que le
    bénévole : la coordination peut remettre l'attestation de qui a atteint le seuil."""
    participation = await engagements.participation(session, campagne, profil)
    progression = await _progression(session, campagne, profil, participation)
    permis = progression["seuil_atteint"] if par_la_coordination else progression["telechargeable"]
    if not permis:
        raise conflit(engagements.refus(progression))
    # Un numéro par bénévole et par campagne, gardé d'un téléchargement à l'autre : c'est lui
    # que la vérification en ligne retrouve. Chaque remise est aussi notée au journal.
    emise = await identite.emettre(session, campagne, profil)
    contenu = documents.attestation_pdf(
        identite.attestation(
            campagne,
            f"{profil.prenom} {profil.nom}",
            emise.numero,
            emise.emise_le,
            participation,
            await identite.document(session, campagne, parametres(request)),
            parametres(request),
        )
    )
    acces.tracer(
        session, ctx, request, "attestation.emise", "attestation", emise.numero,
        {"campagne": campagne.reference, "profil": str(profil.id)},
    )  # fmt: skip
    await session.commit()
    return Response(
        contenu,
        media_type=PDF,
        headers={
            "Content-Disposition": f'attachment; filename="attestation-{campagne.reference}.pdf"'
        },
    )


@routeur.get("/espace-benevole/engagements", summary="Mes attestations et mon avis, par campagne")
async def mes_engagements(
    request: Request,
    ctx: Contexte = Depends(BENEVOLE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    profil = await fiche_benevole(session, ctx)
    campagnes = []
    for campagne in await campagnes_nommees(session, ctx):
        participation = await engagements.participation(session, campagne, profil)
        progression = await _progression(session, campagne, profil, participation)
        ouvert = engagements.avis_ouvert(campagne)
        campagnes.append(
            {
                "reference": campagne.reference,
                "nom": campagne.nom,
                # Téléchargeable maintenant : seuil atteint et téléchargements ouverts.
                "attestable": progression["telechargeable"],
                "progression": progression,
                "participation": documents.lignes_participation(participation),
                "avis_ouvert": ouvert,
                "avis_donne": ouvert and await engagements.a_repondu(session, ctx, campagne),
                # Campagne finie : l'attestation est mise en avant, avec le dernier jour pour la
                # télécharger (après, les missions qui la fondent sont effacées).
                "terminee": engagements.terminee(campagne),
                "conservation_jusqu_au": acces.fin_de_conservation(campagne, parametres(request)),
            }
        )
    return {
        "campagnes": campagnes,
        "questions": engagements.questions(),
        "notes": engagements.notes(),
    }


@routeur.get(
    "/espace-benevole/attestation/{reference}",
    summary="Mon attestation de participation (PDF)",
    dependencies=[LIMITE],
)
async def mon_attestation(
    reference: str,
    request: Request,
    ctx: Contexte = Depends(BENEVOLE),
    session: AsyncSession = Depends(session_db),
) -> Response:
    profil = await fiche_benevole(session, ctx)
    campagne = await acces.campagne(session, ctx, reference)
    return await _attestation(session, ctx, request, campagne, profil)


@routeur.post(
    "/espace-benevole/avis",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Donner mon avis sur la campagne (une fois, sans mon nom)",
    dependencies=[LIMITE],
)
async def donner_mon_avis(
    donnees: AvisEntree,
    ctx: Contexte = Depends(BENEVOLE),
    session: AsyncSession = Depends(session_db),
) -> None:
    """Quatre réponses fermées, ajoutées à des totaux. Rien ne relie une réponse à un compte :
    seul le fait d'avoir répondu est noté, pour ne pas compter deux fois."""
    await fiche_benevole(session, ctx)
    campagne = await acces.campagne(session, ctx, donnees.campagne)
    if not engagements.avis_ouvert(campagne):
        raise conflit(
            "Cette campagne ne reçoit pas d'avis en ce moment : il s'ouvre la dernière semaine."
        )
    if await engagements.a_repondu(session, ctx, campagne):
        raise conflit("Votre avis est déjà enregistré. Merci.")
    await engagements.donner_avis(session, ctx, campagne, donnees)
    await session.commit()


@routeur.get(
    "/campagnes/{reference}/attestations/{profil_id}",
    summary="L'attestation d'un bénévole, remise par la coordination (PDF)",
)
async def attestation_d_un_benevole(
    reference: str,
    profil_id: UUID,
    request: Request,
    ctx: Contexte = Depends(COORDINATEUR),
    session: AsyncSession = Depends(session_db),
) -> Response:
    campagne = await acces.campagne(session, ctx, reference)
    acces.nominatif_ouvert(campagne, parametres(request))
    profil = await session.get(Profil, profil_id)
    if profil is None or profil.efface_le:
        raise introuvable("Fiche inconnue")
    return await _attestation(session, ctx, request, campagne, profil, par_la_coordination=True)
