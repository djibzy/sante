"""Les fichiers d'une campagne : déposer, ranger, remettre, télécharger.

Le pilotage dépose ; la coordination lit tout ; un bénévole ou un partenaire ne télécharge que ce
qui lui est remis. Un fichier rattaché à un contenu fait partie de sa version : il n'est remis
qu'une fois cette version validée, et le déposer ou le retirer demande une nouvelle validation.
"""

from pathlib import Path
from typing import Any
from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from campagnes import acces, fichiers, vues
from campagnes.acces import Contexte
from campagnes.models import Campagne, Contenu, Fichier
from campagnes.referentiel import (
    COORDINATION,
    LIBELLES_FICHIER,
    CategorieFichier,
    Cycle,
    Role,
    StatutContenu,
)
from campagnes.routes import (
    BENEVOLE,
    COORDINATEUR,
    PILOTE,
    campagnes_nommees,
    conflit,
    fiche_benevole,
    introuvable,
    invalide,
    parametres,
)
from campagnes.schemas import FichierReglages
from socle.db import session_db
from socle.limites import LimiteParCompte

routeur = APIRouter(prefix="/api/v1", tags=["fichiers"])
TOUS = acces.exiger(*Role)
LIMITE_DEPOTS = Depends(LimiteParCompte("depots-fichiers", nombre=60, secondes=600))


def dossier(request: Request) -> Path:
    return fichiers.dossier(parametres(request))


def _nouvelle_version(contenu: Contenu) -> None:
    """Un fichier arrive ou part : le contenu n'est plus celui qui a été validé."""
    contenu.version += 1
    contenu.valide_direction = contenu.valide_medical = False
    contenu.version_approuvee = contenu.approuve_le = contenu.approuve_par = None
    if contenu.statut in (StatutContenu.PRET, StatutContenu.PUBLIE):
        contenu.statut, contenu.publie_le = StatutContenu.A_VALIDER, None
    contenu.revision += 1


async def _contenus(session: AsyncSession, lignes: list[Fichier]) -> dict[UUID, Contenu]:
    voulus = {f.contenu_id for f in lignes if f.contenu_id}
    if not voulus:
        return {}
    return {c.id: c for c in await session.scalars(select(Contenu).where(Contenu.id.in_(voulus)))}


def _vues(lignes: list[Fichier], contenus: dict[UUID, Contenu], equipe: bool) -> list[Any]:
    return [
        vues.fichier(f, contenus.get(f.contenu_id) if f.contenu_id else None, equipe=equipe)
        for f in lignes
    ]


@routeur.get("/campagnes/{reference}/fichiers", summary="Les fichiers de la campagne")
async def lister_les_fichiers(
    reference: str,
    request: Request,
    ctx: Contexte = Depends(COORDINATEUR),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    campagne = await acces.campagne(session, ctx, reference)
    lignes = list(
        await session.scalars(
            select(Fichier).where(Fichier.campagne_id == campagne.id).order_by(Fichier.id.desc())
        )
    )
    p = parametres(request)
    return {
        "fichiers": _vues(lignes, await _contenus(session, lignes), equipe=True),
        "categories": [{"cle": c.value, "libelle": LIBELLES_FICHIER[c]} for c in CategorieFichier],
        "types_admis": fichiers.TYPES_ADMIS,
        "taille_max": p.fichier_taille_max,
        "place": {
            "fichiers": len(lignes),
            "fichiers_max": p.fichiers_max_par_campagne,
            "octets": sum(f.taille for f in lignes),
            "octets_max": p.fichiers_octets_max_par_campagne,
        },
        "attestation": fichiers.ATTESTATION,
    }


@routeur.post(
    "/campagnes/{reference}/fichiers",
    status_code=status.HTTP_201_CREATED,
    summary="Déposer un fichier",
    dependencies=[LIMITE_DEPOTS],
)
async def deposer_un_fichier(
    reference: str,
    request: Request,
    fichier: UploadFile = File(...),
    categorie: CategorieFichier = Form(CategorieFichier.SUPPORT),
    contenu_id: UUID | None = Form(None),
    pour_benevoles: bool = Form(False),
    pour_partenaires: bool = Form(False),
    atteste: bool = Form(False),
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    p = parametres(request)
    campagne = await acces.campagne(session, ctx, reference, verrou=True)
    acces.evaluable(campagne)
    if not atteste:
        raise invalide(f"Avant de déposer, attestez : {fichiers.ATTESTATION}")
    contenu: Contenu | None = None
    if contenu_id:
        acces.ouverte(campagne)
        contenu = await session.get(Contenu, contenu_id, with_for_update=True)
        if contenu is None or contenu.campagne_id != campagne.id:
            raise invalide("Ce contenu n'appartient pas à cette campagne.")
    octets = await fichier.read(p.fichier_taille_max + 1)
    if len(octets) > p.fichier_taille_max:
        raise HTTPException(
            status.HTTP_413_CONTENT_TOO_LARGE,
            f"Fichier trop lourd : {p.fichier_taille_max // (1024 * 1024)} Mo au plus.",
        )
    if not octets:
        raise invalide("Ce fichier est vide.")
    try:
        # Lire le type et réencoder une image : hors de la boucle, le temps du calcul.
        reconnu = await run_in_threadpool(fichiers.reconnaitre, octets)
    except fichiers.FichierRefuse as exc:
        raise invalide(str(exc)) from exc
    nombre, poids = (
        await session.execute(
            select(func.count(), func.coalesce(func.sum(Fichier.taille), 0)).where(
                Fichier.campagne_id == campagne.id
            )
        )
    ).one()
    if nombre >= p.fichiers_max_par_campagne:
        raise conflit("Cette campagne a atteint son nombre maximal de fichiers.")
    if poids + len(reconnu.contenu) > p.fichiers_octets_max_par_campagne:
        raise conflit(
            "La place réservée aux fichiers de cette campagne est pleine : retirez-en, ou "
            "partagez les plus lourds par un lien."
        )
    depose = Fichier(
        campagne_id=campagne.id,
        contenu_id=contenu.id if contenu else None,
        categorie=categorie,
        nom=fichiers.nom_propre(fichier.filename or "", reconnu.extension),
        type_mime=reconnu.type_mime,
        extension=reconnu.extension,
        taille=len(reconnu.contenu),
        empreinte=fichiers.empreinte(reconnu.contenu),
        pour_benevoles=pour_benevoles,
        pour_partenaires=pour_partenaires,
        depose_par=ctx.compte_id,
    )
    session.add(depose)
    await session.flush()
    if contenu:
        _nouvelle_version(contenu)
    acces.tracer(
        session, ctx, request, "fichier.depose", "fichier", depose.id,
        {
            "campagne": campagne.reference, "categorie": depose.categorie,
            "type": depose.type_mime, "taille": depose.taille, "empreinte": depose.empreinte[:16],
        },
    )  # fmt: skip
    # Le fichier s'écrit avant l'enregistrement : une ligne sans fichier ne doit pas exister.
    # L'inverse (un fichier sans ligne, si l'enregistrement échoue) est ramassé par l'entretien.
    await run_in_threadpool(fichiers.ecrire, dossier(request), depose, reconnu.contenu)
    await session.commit()
    return vues.fichier(depose, contenu)


async def _fichier(
    session: AsyncSession, ctx: Contexte, fichier_id: UUID, *, verrou: bool = False
) -> tuple[Fichier, Campagne]:
    fichier = await session.get(Fichier, fichier_id, with_for_update=verrou)
    if fichier is None or not ctx.couvre(fichier.campagne_id):
        raise introuvable("Fichier inconnu")
    return fichier, await acces.campagne_par_id(session, ctx, fichier.campagne_id)


def remis(ctx: Contexte, fichier: Fichier, contenu: Contenu | None, campagne: Campagne) -> bool:
    """Ce compte a-t-il le droit de lire ce fichier ? La coordination, tout ; un bénévole ou un
    partenaire, ce qui lui est remis, et seulement d'un contenu dont la version est validée."""
    if ctx.role in COORDINATION:
        return True
    if contenu is not None and not vues.contenu_approuve(contenu, campagne):
        return False
    if ctx.role == Role.BENEVOLE:
        return fichier.pour_benevoles and campagne.cycle != Cycle.BROUILLON
    if ctx.role == Role.PARTENAIRE:
        return fichier.pour_partenaires and campagne.portail_partenaire
    return False


@routeur.get("/fichiers/{fichier_id}", summary="Télécharger un fichier")
async def telecharger_un_fichier(
    fichier_id: UUID,
    request: Request,
    ctx: Contexte = Depends(TOUS),
    session: AsyncSession = Depends(session_db),
) -> FileResponse:
    fichier, campagne = await _fichier(session, ctx, fichier_id)
    contenu = await session.get(Contenu, fichier.contenu_id) if fichier.contenu_id else None
    if not remis(ctx, fichier, contenu, campagne):
        raise introuvable("Fichier inconnu")
    cible = fichiers.chemin(dossier(request), fichier)
    if not await run_in_threadpool(cible.is_file):
        raise introuvable("Ce fichier n'est plus sur le serveur : déposez-le de nouveau.")
    return FileResponse(
        cible,
        media_type=fichier.type_mime,
        headers={
            # Toujours un téléchargement : le navigateur n'interprète jamais le fichier.
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(fichier.nom)}",
            "X-Content-Type-Options": "nosniff",
        },
    )


@routeur.patch("/fichiers/{fichier_id}", summary="Renommer, ranger, remettre un fichier")
async def regler_un_fichier(
    fichier_id: UUID,
    donnees: FichierReglages,
    request: Request,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    fichier, campagne = await _fichier(session, ctx, fichier_id, verrou=True)
    acces.verifier_revision(fichier, donnees.revision_attendue)
    acces.evaluable(campagne)
    fichier.nom = fichiers.nom_propre(donnees.nom, fichier.extension)
    fichier.categorie = donnees.categorie
    fichier.pour_benevoles = donnees.pour_benevoles
    fichier.pour_partenaires = donnees.pour_partenaires
    fichier.revision += 1
    acces.tracer(
        session, ctx, request, "fichier.regle", "fichier", fichier.id,
        {
            "campagne": campagne.reference, "pour_benevoles": fichier.pour_benevoles,
            "pour_partenaires": fichier.pour_partenaires,
        },
    )  # fmt: skip
    await session.commit()
    contenu = await session.get(Contenu, fichier.contenu_id) if fichier.contenu_id else None
    return vues.fichier(fichier, contenu)


@routeur.delete(
    "/fichiers/{fichier_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Retirer un fichier"
)
async def supprimer_un_fichier(
    fichier_id: UUID,
    request: Request,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> None:
    fichier, campagne = await _fichier(session, ctx, fichier_id, verrou=True)
    acces.evaluable(campagne)
    if fichier.contenu_id:
        acces.ouverte(campagne)
        contenu = await session.get(Contenu, fichier.contenu_id, with_for_update=True)
        if contenu is not None:
            _nouvelle_version(contenu)
    cible = fichiers.chemin(dossier(request), fichier)
    acces.tracer(
        session, ctx, request, "fichier.supprime", "fichier", fichier.id,
        {"campagne": campagne.reference, "empreinte": fichier.empreinte[:16]},
    )  # fmt: skip
    await session.delete(fichier)
    await session.commit()
    await run_in_threadpool(fichiers.retirer, dossier(request), [cible])


@routeur.get("/espace-benevole/fichiers", summary="Les supports qui me sont remis")
async def mes_supports(
    ctx: Contexte = Depends(BENEVOLE), session: AsyncSession = Depends(session_db)
) -> dict[str, Any]:
    """Par campagne : le kit de la campagne et les fichiers des contenus validés."""
    await fiche_benevole(session, ctx)
    campagnes = []
    for campagne in await campagnes_nommees(session, ctx):
        if campagne.cycle == Cycle.BROUILLON:
            continue
        lignes = list(
            await session.scalars(
                select(Fichier)
                .where(Fichier.campagne_id == campagne.id, Fichier.pour_benevoles)
                .order_by(Fichier.id)
            )
        )
        contenus = await _contenus(session, lignes)
        remises = [
            f
            for f in lignes
            if remis(ctx, f, contenus.get(f.contenu_id) if f.contenu_id else None, campagne)
        ]
        campagnes.append(
            {
                "reference": campagne.reference,
                "nom": campagne.nom,
                "fichiers": _vues(remises, contenus, equipe=False),
            }
        )
    return {"campagnes": campagnes}
