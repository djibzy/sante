"""Les fichiers d'une campagne : déposer, ranger, remettre, télécharger.

Le pilotage dépose ; la coordination lit tout ; un bénévole ou un partenaire ne télécharge que ce
qui lui est remis. Un fichier rattaché à un contenu fait partie de sa version : il n'est remis
qu'une fois cette version validée, et le déposer ou le retirer demande une nouvelle validation.

Une vidéo s'écrit sur le disque au fil de l'envoi (jusqu'à `video_taille_max`) et peut porter
une miniature ; toutes deux s'effacent un jour après la clôture de la campagne.
"""

import hashlib
from datetime import datetime, timedelta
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
from campagnes.config import ParametresCampagnes
from campagnes.models import Campagne, Contenu, Fichier
from campagnes.referentiel import (
    COORDINATION,
    FERMEES,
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
from socle import uuid7
from socle.db import session_db
from socle.limites import LimiteParCompte

routeur = APIRouter(prefix="/api/v1", tags=["fichiers"])
TOUS = acces.exiger(*Role)
# Un dossier entier se dépose d'un coup (73 fichiers pour une semaine de campagne) : la limite
# laisse passer un lot de 200, le plafond d'une campagne.
LIMITE_DEPOTS = Depends(LimiteParCompte("depots-fichiers", nombre=250, secondes=600))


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


async def _miniatures(session: AsyncSession, lignes: list[Fichier]) -> dict[UUID, Fichier]:
    """La miniature de chacune de ces vidéos, si elle en a une."""
    videos = [f.id for f in lignes if fichiers.est_video(f.type_mime)]
    if not videos:
        return {}
    return {
        m.miniature_de: m
        for m in await session.scalars(select(Fichier).where(Fichier.miniature_de.in_(videos)))
        if m.miniature_de
    }


def efface_le(campagne: Campagne, p: ParametresCampagnes) -> datetime | None:
    """Le moment à partir duquel les vidéos de cette campagne clôturée s'effacent."""
    if campagne.cycle not in FERMEES or campagne.cloturee_le is None:
        return None
    return campagne.cloturee_le + timedelta(days=p.videos_jours_apres_cloture)


async def _vues(
    session: AsyncSession,
    lignes: list[Fichier],
    campagne: Campagne,
    p: ParametresCampagnes,
    equipe: bool,
) -> list[Any]:
    contenus = await _contenus(session, lignes)
    miniatures = await _miniatures(session, lignes)
    fin = efface_le(campagne, p)
    return [
        vues.fichier(
            f,
            contenus.get(f.contenu_id) if f.contenu_id else None,
            equipe=equipe,
            miniature=miniatures.get(f.id),
            efface_le=fin if fichiers.est_video(f.type_mime) else None,
        )
        for f in lignes
    ]


def cibles_valides(cibles: list[str]) -> list[str]:
    """Les réseaux et formats visés, vérifiés et dans l'ordre du catalogue, sans doublon."""
    admises = vues.CIBLES
    inconnues = [c for c in cibles if c not in admises]
    if inconnues:
        raise invalide(f"Réseau ou format inconnu : {', '.join(inconnues[:3])}.")
    return [c for c in admises if c in set(cibles)]


def _trop_lourd(octets_max: int) -> HTTPException:
    return HTTPException(
        status.HTTP_413_CONTENT_TOO_LARGE,
        f"Fichier trop lourd : {octets_max // (1024 * 1024)} Mo au plus.",
    )


async def _lire_image(image: UploadFile, p: ParametresCampagnes) -> fichiers.Reconnu:
    """Une miniature : lue en mémoire (une image), vérifiée et nettoyée."""
    octets = await image.read(p.fichier_taille_max + 1)
    if len(octets) > p.fichier_taille_max:
        raise _trop_lourd(p.fichier_taille_max)
    try:
        return await run_in_threadpool(fichiers.reconnaitre_miniature, octets)
    except fichiers.FichierRefuse as exc:
        raise invalide(str(exc)) from exc


async def _ecrire_en_flux(
    envoi: UploadFile, debut: bytes, cible: Path, octets_max: int
) -> tuple[int, str]:
    """Une vidéo, écrite morceau par morceau à côté de sa place (jamais toute en mémoire) :
    rend sa taille et son empreinte. Le fichier partiel est retiré si l'envoi échoue ; renommé
    à sa place par l'appelant une fois la ligne enregistrée."""
    en_cours = fichiers.partiel(cible)
    await run_in_threadpool(en_cours.parent.mkdir, parents=True, exist_ok=True)
    somme, taille = hashlib.sha256(), 0
    sortie = await run_in_threadpool(en_cours.open, "wb")
    try:
        morceau = debut
        while morceau:
            taille += len(morceau)
            if taille > octets_max:
                raise _trop_lourd(octets_max)
            somme.update(morceau)
            await run_in_threadpool(sortie.write, morceau)
            morceau = await envoi.read(1024 * 1024)
    except BaseException:
        sortie.close()
        en_cours.unlink(missing_ok=True)
        raise
    await run_in_threadpool(sortie.close)
    return taille, somme.hexdigest()


def _miniature_de(video: Fichier, image: fichiers.Reconnu, ctx: Contexte) -> Fichier:
    racine = video.nom.rsplit(".", 1)[0]
    return Fichier(
        campagne_id=video.campagne_id,
        miniature_de=video.id,
        categorie=video.categorie,
        nom=fichiers.nom_propre(f"Miniature de {racine}", image.extension),
        type_mime=image.type_mime,
        extension=image.extension,
        taille=len(image.contenu),
        empreinte=fichiers.empreinte(image.contenu),
        depose_par=ctx.compte_id,
    )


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
    # Une miniature est montrée avec sa vidéo, pas seule ; elle compte dans la place prise.
    listes = [f for f in lignes if f.miniature_de is None]
    return {
        "fichiers": await _vues(session, listes, campagne, p, equipe=True),
        "categories": [{"cle": c.value, "libelle": LIBELLES_FICHIER[c]} for c in CategorieFichier],
        "types_admis": fichiers.TYPES_ADMIS,
        "taille_max": p.fichier_taille_max,
        "video_taille_max": p.video_taille_max,
        "videos_jours_apres_cloture": p.videos_jours_apres_cloture,
        "place": {
            "fichiers": len(listes),
            "fichiers_max": p.fichiers_max_par_campagne,
            "octets": sum(f.taille for f in lignes),
            "octets_max": p.fichiers_octets_max_par_campagne,
        },
        "attestation": fichiers.ATTESTATION,
        "cibles": [{"cle": c, "libelle": libelle} for c, libelle in vues.CIBLES.items()],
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
    miniature: UploadFile | None = File(None),
    categorie: CategorieFichier = Form(CategorieFichier.SUPPORT),
    contenu_id: UUID | None = Form(None),
    pour_benevoles: bool = Form(False),
    pour_partenaires: bool = Form(False),
    cibles: list[str] = Form([]),
    atteste: bool = Form(False),
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    p = parametres(request)
    campagne = await acces.campagne(session, ctx, reference, verrou=True)
    acces.evaluable(campagne)
    if not atteste:
        raise invalide(f"Avant de déposer, attestez : {fichiers.ATTESTATION}")
    visees = cibles_valides([c for c in cibles if c])
    contenu: Contenu | None = None
    if contenu_id:
        acces.ouverte(campagne)
        contenu = await session.get(Contenu, contenu_id, with_for_update=True)
        if contenu is None or contenu.campagne_id != campagne.id:
            raise invalide("Ce contenu n'appartient pas à cette campagne.")
    nombre = await session.scalar(
        select(func.count()).where(
            Fichier.campagne_id == campagne.id, Fichier.miniature_de.is_(None)
        )
    )
    poids = (
        await session.scalar(
            select(func.coalesce(func.sum(Fichier.taille), 0)).where(
                Fichier.campagne_id == campagne.id
            )
        )
        or 0
    )
    if (nombre or 0) >= p.fichiers_max_par_campagne:
        raise conflit("Cette campagne a atteint son nombre maximal de fichiers.")

    debut = await fichier.read(64 * 1024)
    if not debut:
        raise invalide("Ce fichier est vide.")
    nature = fichiers.nature(debut)
    if nature is None:
        raise invalide(f"Type de fichier non admis. Déposez : {fichiers.TYPES_ADMIS}.")
    video = fichiers.est_video(nature[1])
    image = await _lire_image(miniature, p) if miniature is not None and miniature.size else None
    if image is not None and not video:
        raise invalide("Une miniature s'ajoute à une vidéo seulement.")

    depose = Fichier(
        id=uuid7(),
        campagne_id=campagne.id,
        contenu_id=contenu.id if contenu else None,
        categorie=categorie,
        nom=fichiers.nom_propre(fichier.filename or "", nature[0]),
        type_mime=nature[1],
        extension=nature[0],
        pour_benevoles=pour_benevoles,
        pour_partenaires=pour_partenaires,
        cibles=visees,
        depose_par=ctx.compte_id,
    )
    cible = fichiers.chemin(dossier(request), depose)
    reconnu: fichiers.Reconnu | None = None
    if video:
        depose.taille, depose.empreinte = await _ecrire_en_flux(
            fichier, debut, cible, p.video_taille_max
        )
    else:
        octets = debut + await fichier.read(p.fichier_taille_max + 1 - len(debut))
        if len(octets) > p.fichier_taille_max:
            raise _trop_lourd(p.fichier_taille_max)
        try:
            # Lire le type et réencoder une image : hors de la boucle, le temps du calcul.
            reconnu = await run_in_threadpool(fichiers.reconnaitre, octets)
        except fichiers.FichierRefuse as exc:
            raise invalide(str(exc)) from exc
        depose.taille, depose.empreinte = len(reconnu.contenu), fichiers.empreinte(reconnu.contenu)
    ajout = depose.taille + (len(image.contenu) if image else 0)
    if poids + ajout > p.fichiers_octets_max_par_campagne:
        if video:
            await run_in_threadpool(fichiers.partiel(cible).unlink, missing_ok=True)
        raise conflit(
            "La place réservée aux fichiers de cette campagne est pleine : retirez-en, ou "
            "partagez les plus lourds par un lien."
        )
    session.add(depose)
    await session.flush()
    vignette = _miniature_de(depose, image, ctx) if image else None
    if vignette is not None:
        session.add(vignette)
        await session.flush()
    if contenu:
        _nouvelle_version(contenu)
    acces.tracer(
        session, ctx, request, "fichier.depose", "fichier", depose.id,
        {
            "campagne": campagne.reference, "categorie": depose.categorie,
            "type": depose.type_mime, "taille": depose.taille, "empreinte": depose.empreinte[:16],
            "miniature": vignette is not None, "cibles": visees,
        },
    )  # fmt: skip
    # Le fichier s'écrit avant l'enregistrement : une ligne sans fichier ne doit pas exister.
    # L'inverse (un fichier sans ligne, si l'enregistrement échoue) est ramassé par l'entretien.
    if reconnu is not None:
        await run_in_threadpool(fichiers.ecrire, dossier(request), depose, reconnu.contenu)
    else:
        await run_in_threadpool(fichiers.partiel(cible).replace, cible)
    if vignette is not None and image is not None:
        await run_in_threadpool(fichiers.ecrire, dossier(request), vignette, image.contenu)
    await session.commit()
    return vues.fichier(depose, contenu, miniature=vignette)


@routeur.put("/fichiers/{fichier_id}/miniature", summary="Donner une miniature à une vidéo")
async def donner_une_miniature(
    fichier_id: UUID,
    request: Request,
    miniature: UploadFile = File(...),
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    """Ajoute ou remplace la miniature d'une vidéo. Elle ne change pas la version validée d'un
    contenu : c'est l'aperçu de la vidéo, pas ce qui est publié."""
    p = parametres(request)
    video, campagne = await _fichier(session, ctx, fichier_id, verrou=True)
    acces.evaluable(campagne)
    if not fichiers.est_video(video.type_mime):
        raise invalide("Une miniature s'ajoute à une vidéo seulement.")
    image = await _lire_image(miniature, p)
    ancienne = (await _miniatures(session, [video])).get(video.id)
    poids = await session.scalar(
        select(func.coalesce(func.sum(Fichier.taille), 0)).where(Fichier.campagne_id == campagne.id)
    )
    liberee = ancienne.taille if ancienne else 0
    if (poids or 0) - liberee + len(image.contenu) > p.fichiers_octets_max_par_campagne:
        raise conflit("La place réservée aux fichiers de cette campagne est pleine.")
    a_retirer: list[Path] = []
    if ancienne is not None:
        a_retirer.append(fichiers.chemin(dossier(request), ancienne))
        await session.delete(ancienne)
        await session.flush()
    vignette = _miniature_de(video, image, ctx)
    session.add(vignette)
    await session.flush()
    acces.tracer(
        session, ctx, request, "fichier.miniature", "fichier", video.id,
        {"campagne": campagne.reference, "remplacee": ancienne is not None},
    )  # fmt: skip
    await run_in_threadpool(fichiers.ecrire, dossier(request), vignette, image.contenu)
    await session.commit()
    await run_in_threadpool(fichiers.retirer, dossier(request), a_retirer)
    contenu = await session.get(Contenu, video.contenu_id) if video.contenu_id else None
    return vues.fichier(video, contenu, miniature=vignette, efface_le=efface_le(campagne, p))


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
    # Une miniature se lit avec les droits de sa vidéo.
    reference = (
        await session.get(Fichier, fichier.miniature_de) if fichier.miniature_de else fichier
    )
    if reference is None:
        raise introuvable("Fichier inconnu")
    contenu = await session.get(Contenu, reference.contenu_id) if reference.contenu_id else None
    if not remis(ctx, reference, contenu, campagne):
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
    fichier.cibles = cibles_valides(donnees.cibles)
    fichier.revision += 1
    acces.tracer(
        session, ctx, request, "fichier.regle", "fichier", fichier.id,
        {
            "campagne": campagne.reference, "pour_benevoles": fichier.pour_benevoles,
            "pour_partenaires": fichier.pour_partenaires, "cibles": fichier.cibles,
        },
    )  # fmt: skip
    await session.commit()
    contenu = await session.get(Contenu, fichier.contenu_id) if fichier.contenu_id else None
    miniature = (await _miniatures(session, [fichier])).get(fichier.id)
    return vues.fichier(
        fichier, contenu, miniature=miniature, efface_le=efface_le(campagne, parametres(request))
    )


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
    cibles = [fichiers.chemin(dossier(request), fichier)]
    # La miniature part avec sa vidéo (en cascade dans la base, ici sur le disque).
    cibles += [
        fichiers.chemin(dossier(request), m)
        for m in (await _miniatures(session, [fichier])).values()
    ]
    acces.tracer(
        session, ctx, request, "fichier.supprime", "fichier", fichier.id,
        {"campagne": campagne.reference, "empreinte": fichier.empreinte[:16]},
    )  # fmt: skip
    await session.delete(fichier)
    await session.commit()
    await run_in_threadpool(fichiers.retirer, dossier(request), cibles)


@routeur.get("/espace-benevole/fichiers", summary="Les supports qui me sont remis")
async def mes_supports(
    request: Request,
    ctx: Contexte = Depends(BENEVOLE),
    session: AsyncSession = Depends(session_db),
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
                "fichiers": await _vues(
                    session, remises, campagne, parametres(request), equipe=False
                ),
            }
        )
    return {"campagnes": campagnes}
