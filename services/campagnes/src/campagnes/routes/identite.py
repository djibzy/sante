"""L'identité d'une campagne (logo, couleur, slogan, signataire des attestations), les
attestations de ses bénévoles en un seul PDF, et la vérification publique d'une attestation.

Le logo se lit par l'API, comme tout fichier : par qui a un rôle sur la campagne, ou par qui
demande à la rejoindre tant que son recrutement est ouvert. Jamais par une adresse publique.
"""

import re
from typing import Any

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from campagnes import acces, documents, engagements, fichiers, horloge, identite
from campagnes.acces import Contexte
from campagnes.models import Affectation, AttestationEmise, Campagne, Fichier, Profil
from campagnes.referentiel import FERMEES
from campagnes.routes import (
    COORDINATEUR,
    PILOTE,
    conflit,
    introuvable,
    invalide,
    parametres,
)
from campagnes.routes.campagnes import _detail
from campagnes.schemas import IdentiteEntree
from socle.db import session_db
from socle.limites import LimiteDebit, LimiteParCompte

routeur = APIRouter(prefix="/api/v1", tags=["identité et attestations"])
PDF = "application/pdf"
LOT_MAX = 500
EXEMPLE = {
    "formation": {"missions": 1, "heures": 0.0, "dernier_jour": None},
    "terrain": {"missions": 3, "heures": 7.5, "dernier_jour": None},
    "direct": {"missions": 1, "heures": 0.0, "dernier_jour": None},
    "publications": 12,
    "attestable": True,
}


def _pdf(contenu: bytes, nom: str) -> Response:
    return Response(
        contenu, media_type=PDF, headers={"Content-Disposition": f'attachment; filename="{nom}"'}
    )


@routeur.put("/campagnes/{reference}/identite", summary="Logo, couleur, slogan et signataire")
async def regler_l_identite(
    reference: str,
    donnees: IdentiteEntree,
    request: Request,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    campagne = await acces.campagne(session, ctx, reference, verrou=True)
    acces.verifier_revision(campagne, donnees.revision_attendue)
    acces.evaluable(campagne)  # les attestations se remettent aussi après la clôture
    if donnees.logo_id is not None:
        fichier = await session.get(Fichier, donnees.logo_id)
        if fichier is None or fichier.campagne_id != campagne.id:
            raise invalide("Ce logo n'est pas un fichier de la campagne.")
        if not fichier.type_mime.startswith("image/"):
            raise invalide("Le logo doit être une image (PNG, JPEG ou WebP).")
    campagne.slogan = donnees.slogan
    campagne.couleur = donnees.couleur
    campagne.logo_id = donnees.logo_id
    campagne.signataire_nom = donnees.signataire_nom
    campagne.signataire_fonction = donnees.signataire_fonction
    campagne.revision += 1
    acces.tracer(
        session, ctx, request, "campagne.identite", "campagne", campagne.reference,
        {"logo": campagne.logo_id is not None, "couleur": campagne.couleur},
    )  # fmt: skip
    await session.commit()
    return await _detail(session, ctx, request, campagne)


@routeur.get("/campagnes/{reference}/logo", summary="Le logo de la campagne (image)")
async def lire_le_logo(
    reference: str,
    request: Request,
    ctx: Contexte = Depends(acces.contexte),
    session: AsyncSession = Depends(session_db),
) -> FileResponse:
    trouvee = await session.scalar(
        select(Campagne).where(Campagne.numero == acces.numero(reference))
    )
    recrute = trouvee is not None and trouvee.recrutement_ouvert and trouvee.cycle not in FERMEES
    if trouvee is None or not (ctx.couvre(trouvee.id) or recrute):
        raise introuvable("Campagne inconnue")
    fichier = await identite.logo(session, trouvee)
    if fichier is None:
        raise introuvable("Cette campagne n'a pas de logo.")
    cible = fichiers.chemin(fichiers.dossier(parametres(request)), fichier)
    if not await run_in_threadpool(cible.is_file):
        raise introuvable("Ce logo n'est plus sur le serveur : déposez-le de nouveau.")
    return FileResponse(
        cible,
        media_type=fichier.type_mime,
        headers={"Cache-Control": "private, max-age=3600", "X-Content-Type-Options": "nosniff"},
    )


@routeur.get(
    "/campagnes/{reference}/attestation-exemple",
    summary="Une attestation d'exemple, pour voir la présentation (PDF)",
    dependencies=[Depends(LimiteParCompte("attestation-exemple", nombre=30, secondes=600))],
)
async def attestation_d_exemple(
    reference: str,
    request: Request,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> Response:
    campagne = await acces.campagne(session, ctx, reference)
    exemple = identite.attestation(
        campagne,
        "Prénom Nom",
        f"AT-{campagne.numero}-EXEMPLE0",
        horloge.aujourd_hui(),
        EXEMPLE,
        await identite.document(session, campagne, parametres(request)),
        parametres(request),
        exemple=True,
    )
    return _pdf(documents.attestation_pdf(exemple), f"attestation-exemple-{campagne.reference}.pdf")


@routeur.get(
    "/campagnes/{reference}/attestations",
    summary="Les attestations de tous les bénévoles de la campagne, une page chacun (PDF)",
    dependencies=[Depends(LimiteParCompte("attestations-lot", nombre=6, secondes=600))],
)
async def attestations_en_lot(
    reference: str,
    request: Request,
    ctx: Contexte = Depends(COORDINATEUR),
    session: AsyncSession = Depends(session_db),
) -> Response:
    """Pour imprimer, signer et tamponner en une fois. Chaque bénévole garde son numéro."""
    campagne = await acces.campagne(session, ctx, reference)
    acces.nominatif_ouvert(campagne, parametres(request))
    profils = list(
        await session.scalars(
            select(Profil)
            .where(
                Profil.id.in_(
                    select(Affectation.profil_id).where(Affectation.campagne_id == campagne.id)
                ),
                Profil.efface_le.is_(None),
            )
            .order_by(Profil.nom, Profil.prenom, Profil.id)
            .limit(LOT_MAX + 1)
        )
    )
    if len(profils) > LOT_MAX:
        raise conflit(
            f"Plus de {LOT_MAX} bénévoles : téléchargez les attestations une par une, depuis "
            "les missions."
        )
    identite_doc = await identite.document(session, campagne, parametres(request))
    pages = []
    for profil in profils:
        participation = await engagements.participation(session, campagne, profil)
        if not participation["attestable"]:
            continue
        emise = await identite.emettre(session, campagne, profil)
        pages.append(
            identite.attestation(
                campagne,
                f"{profil.prenom} {profil.nom}",
                emise.numero,
                emise.emise_le,
                participation,
                identite_doc,
                parametres(request),
            )
        )
    if not pages:
        raise conflit(
            "Aucun bénévole n'a encore de mission tenue ni de publication déclarée dans cette "
            "campagne."
        )
    contenu = await run_in_threadpool(
        documents.attestations_pdf, pages, f"Attestations de la campagne {campagne.reference}"
    )
    acces.tracer(
        session, ctx, request, "attestation.lot", "campagne", campagne.reference,
        {"nombre": len(pages)},
    )  # fmt: skip
    await session.commit()
    return _pdf(contenu, f"attestations-{campagne.reference}.pdf")


@routeur.get(
    "/attestations/{numero}",
    summary="Vérifier une attestation (ouvert à tous, sans compte)",
    dependencies=[Depends(LimiteDebit("verification-attestations", nombre=30, secondes=600))],
)
async def verifier_une_attestation(
    numero: str, request: Request, session: AsyncSession = Depends(session_db)
) -> dict[str, Any]:
    numero = numero.strip().upper()
    if not re.fullmatch(identite.FORMAT_NUMERO, numero):
        raise introuvable("Aucune attestation ne porte ce numéro.")
    trouvee = await session.scalar(
        select(AttestationEmise).where(AttestationEmise.numero == numero)
    )
    campagne = await session.get(Campagne, trouvee.campagne_id) if trouvee else None
    if trouvee is None or campagne is None:
        raise introuvable("Aucune attestation ne porte ce numéro.")
    return {
        "numero": trouvee.numero,
        "emetteur": parametres(request).nom_service,
        "titulaire": identite.titulaire_public(trouvee.titulaire),
        "campagne": campagne.nom,
        "reference": campagne.reference,
        "periode": documents.periode(campagne.debut_le, campagne.fin_le),
        "commune": campagne.commune,
        "emise_le": trouvee.emise_le,
        "identite": {"couleur": campagne.couleur, "slogan": campagne.slogan},
        "nom_efface": not trouvee.titulaire,
    }
