"""L'identité d'une campagne (logo, couleur, slogan, signataire des attestations), les logos de
plus de ses attestations (structure porteuse, thème, partenaires), son kit d'habillage pour les
photos et les vidéos, les attestations de ses bénévoles en un seul PDF, et la vérification
publique d'une attestation.

Le logo se lit par l'API, comme tout fichier : par qui a un rôle sur la campagne, ou par qui
demande à la rejoindre tant que son recrutement est ouvert. Jamais par une adresse publique.
"""

import re
from collections import Counter
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.responses import FileResponse
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from campagnes import acces, documents, engagements, fichiers, horloge, identite, kit, vues
from campagnes.acces import Contexte
from campagnes.models import (
    Affectation,
    AttestationEmise,
    Campagne,
    Fichier,
    LogoAttestation,
    Profil,
)
from campagnes.referentiel import (
    COORDINATION,
    FERMEES,
    LIBELLES_ROLE_LOGO,
    LOGOS_MAX,
    Cycle,
    OuvertureAttestation,
    Role,
    RoleLogo,
)
from campagnes.routes import (
    COORDINATEUR,
    PILOTE,
    conflit,
    introuvable,
    invalide,
    parametres,
)
from campagnes.routes.campagnes import _detail
from campagnes.schemas import IdentiteEntree, LogosEntree, RegleAttestationEntree
from socle.db import session_db
from socle.limites import LimiteDebit, LimiteParCompte

routeur = APIRouter(prefix="/api/v1", tags=["identité et attestations"])
TOUS = acces.exiger(*Role)
PDF = "application/pdf"
LOT_MAX = 500
EXEMPLE = {
    "formation": {"missions": 1, "heures": 0.0, "dernier_jour": None},
    "terrain": {"missions": 3, "heures": 7.5, "dernier_jour": None},
    "direct": {"missions": 1, "heures": 0.0, "dernier_jour": None},
    "publications": 12,
    "jours": 8,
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
    campagne.mot_diese = donnees.mot_diese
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


@routeur.put(
    "/campagnes/{reference}/regle-attestation",
    summary="Quand l'attestation se débloque et s'ouvre, et si la campagne est rémunérée",
)
async def regler_l_attestation(
    reference: str,
    donnees: RegleAttestationEntree,
    request: Request,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    """`jours_requis` : jours de participation (présence notée ou publication déclarée) qui
    débloquent l'attestation ; pas plus que la campagne n'a de jours. `ouverture` : dès le seuil,
    à la fin de la campagne, ou quand la coordination ouvre (`ouverte`)."""
    campagne = await acces.campagne(session, ctx, reference, verrou=True)
    acces.verifier_revision(campagne, donnees.revision_attendue)
    acces.evaluable(campagne)  # les téléchargements s'ouvrent aussi après la clôture
    duree = engagements.duree(campagne)
    if duree is not None and donnees.jours_requis > duree:
        raise invalide(
            f"La campagne dure {duree} jours : le seuil ne peut pas dépasser {duree} jours."
        )
    campagne.attestation_jours_requis = donnees.jours_requis
    campagne.attestation_ouverture = donnees.ouverture
    if donnees.ouverture == OuvertureAttestation.MANUELLE and donnees.ouverte:
        campagne.attestation_ouverte_le = campagne.attestation_ouverte_le or horloge.maintenant()
    else:
        campagne.attestation_ouverte_le = None
    campagne.remuneree = donnees.remuneree
    campagne.revision += 1
    acces.tracer(
        session, ctx, request, "campagne.regle_attestation", "campagne", campagne.reference,
        {
            "jours_requis": campagne.attestation_jours_requis,
            "ouverture": campagne.attestation_ouverture,
            "ouverte": campagne.attestation_ouverte_le is not None,
            "remuneree": campagne.remuneree,
        },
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
    "/campagnes/{reference}/logos-attestation", summary="Les logos de plus de l'attestation"
)
async def lire_les_logos(
    reference: str,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    campagne = await acces.campagne(session, ctx, reference)
    return await _logos(session, campagne)


async def _logos(session: AsyncSession, campagne: Campagne) -> dict[str, Any]:
    return {
        "logos": [
            vues.logo_attestation(*paire) for paire in await identite.logos(session, campagne)
        ],
        "roles": {role.value: libelle for role, libelle in LIBELLES_ROLE_LOGO.items()},
        "maximum": {role.value: nombre for role, nombre in LOGOS_MAX.items()},
        "revision": campagne.revision,
    }


@routeur.put(
    "/campagnes/{reference}/logos-attestation",
    summary="Régler les logos de plus de l'attestation : structure porteuse, thème, partenaires",
)
async def regler_les_logos(
    reference: str,
    donnees: LogosEntree,
    request: Request,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    """La liste entière, dans l'ordre d'affichage. Un partenaire ne se note qu'avec son accord
    écrit (règle du kit d'identité : aucun partenaire affiché avant son accord)."""
    campagne = await acces.campagne(session, ctx, reference, verrou=True)
    acces.verifier_revision(campagne, donnees.revision_attendue)
    acces.evaluable(campagne)
    comptes = Counter(logo.role for logo in donnees.logos)
    for role, nombre in comptes.items():
        if nombre > LOGOS_MAX[role]:
            raise invalide(
                f"{LIBELLES_ROLE_LOGO[role]} : {LOGOS_MAX[role]} logo(s) au plus sur l'attestation."
            )
    identifiants = {logo.fichier_id for logo in donnees.logos}
    images = set(
        await session.scalars(
            select(Fichier.id).where(
                Fichier.id.in_(identifiants),
                Fichier.campagne_id == campagne.id,
                Fichier.type_mime.startswith("image/"),
            )
        )
    )
    for logo in donnees.logos:
        if logo.fichier_id not in images:
            raise invalide(
                "Chaque logo doit être une image déposée dans les fichiers de la campagne."
            )
        if logo.role == RoleLogo.PARTENAIRE and not logo.nom:
            raise invalide("Donnez le nom de chaque structure partenaire.")
        if logo.role == RoleLogo.PARTENAIRE and not logo.accord:
            raise invalide(
                f"Notez l'accord écrit de « {logo.nom} » (courrier, date) : aucun partenaire "
                "n'apparaît sans son accord."
            )
    await session.execute(delete(LogoAttestation).where(LogoAttestation.campagne_id == campagne.id))
    for position, logo in enumerate(donnees.logos):
        session.add(
            LogoAttestation(
                campagne_id=campagne.id,
                fichier_id=logo.fichier_id,
                role=logo.role,
                nom=logo.nom,
                accord=logo.accord if logo.role == RoleLogo.PARTENAIRE else "",
                position=position,
            )
        )
    campagne.revision += 1
    acces.tracer(
        session, ctx, request, "campagne.logos", "campagne", campagne.reference,
        {role.value: comptes.get(role, 0) for role in RoleLogo},
    )  # fmt: skip
    await session.commit()
    return await _logos(session, campagne)


# --- Le kit de la campagne ------------------------------------------------------------------


def _kit_remis(ctx: Contexte, campagne: Campagne) -> bool:
    """La coordination, toujours ; un bénévole, une fois la campagne lancée ; un partenaire, si
    son espace est ouvert."""
    if ctx.role in COORDINATION:
        return True
    if ctx.role == Role.BENEVOLE:
        return campagne.cycle != Cycle.BROUILLON
    return ctx.role == Role.PARTENAIRE and campagne.portail_partenaire


async def _campagne_du_kit(session: AsyncSession, ctx: Contexte, reference: str) -> Campagne:
    campagne = await acces.campagne(session, ctx, reference)
    if not _kit_remis(ctx, campagne):
        raise introuvable("Le kit de cette campagne n'est pas encore ouvert.")
    return campagne


async def _habillage(
    session: AsyncSession,
    campagne: Campagne,
    request: Request,
    ligne1: str = "",
    ligne2: str = "",
    variante: str = "couleur",
) -> kit.Habillage:
    doc = await identite.document(session, campagne, parametres(request))
    return kit.Habillage(
        nom=campagne.nom,
        couleur=doc.couleur,
        slogan=campagne.slogan,
        mot_diese=campagne.mot_diese,
        logo=doc.logo,
        theme=doc.theme,
        porteur=doc.porteur,
        ligne1=kit.propre(ligne1),
        ligne2=kit.propre(ligne2),
        variante=variante,
    )


@routeur.get("/campagnes/{reference}/kit", summary="Les modèles du kit de la campagne")
async def le_kit(
    reference: str,
    ctx: Contexte = Depends(TOUS),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    campagne = await _campagne_du_kit(session, ctx, reference)
    return {
        "campagne": {"reference": campagne.reference, "nom": campagne.nom},
        "identite": vues.identite(campagne),
        "mot_diese": vues.identite(campagne)["mot_diese"],
        "modeles": [
            {
                "code": m.code,
                "titre": m.titre,
                "usage": m.usage,
                "largeur": m.taille[0],
                "hauteur": m.taille[1],
                "ligne1": m.ligne1,
                "ligne2": m.ligne2,
                "famille": m.famille,
            }
            for m in kit.MODELES.values()
        ],  # fmt: skip
        "variantes": kit.VARIANTES,
    }


Ligne = Annotated[str, Query(max_length=kit.LIGNE_MAX)]


@routeur.get(
    "/campagnes/{reference}/kit/{code}.png",
    summary="Un modèle du kit, adapté (image PNG)",
    dependencies=[Depends(LimiteParCompte("kit-modele", nombre=400, secondes=600))],
)
async def un_modele_du_kit(
    reference: str,
    code: str,
    request: Request,
    variante: str = "couleur",
    ligne1: Ligne = "",
    ligne2: Ligne = "",
    ctx: Contexte = Depends(TOUS),
    session: AsyncSession = Depends(session_db),
) -> Response:
    campagne = await _campagne_du_kit(session, ctx, reference)
    if code not in kit.MODELES:
        raise introuvable("Ce modèle n'existe pas.")
    if variante not in kit.VARIANTES:
        raise invalide("Variante inconnue : couleur, sombre ou clair.")
    habillage = await _habillage(session, campagne, request, ligne1, ligne2, variante)
    image = await run_in_threadpool(kit.png, code, habillage)
    nom = f"{campagne.reference}_{code}_{variante}.png"
    return Response(
        image,
        media_type="image/png",
        headers={
            "Content-Disposition": f'attachment; filename="{nom}"',
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@routeur.get(
    "/campagnes/{reference}/kit.zip",
    summary="Tout le kit de la campagne, avec son mode d'emploi (ZIP)",
    dependencies=[Depends(LimiteParCompte("kit-archive", nombre=6, secondes=600))],
)
async def tout_le_kit(
    reference: str,
    request: Request,
    ctx: Contexte = Depends(TOUS),
    session: AsyncSession = Depends(session_db),
) -> Response:
    campagne = await _campagne_du_kit(session, ctx, reference)
    habillage = await _habillage(session, campagne, request)
    contenu = await run_in_threadpool(kit.archive, habillage)
    return Response(
        contenu,
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="kit-{campagne.reference}.zip"',
            "Cache-Control": "private, no-store",
        },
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
        # Le seuil de jours de la campagne vaut aussi pour le lot.
        if not (
            participation["attestable"]
            and participation["jours"] >= campagne.attestation_jours_requis
        ):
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
            "Aucun bénévole n'a encore atteint le seuil de l'attestation dans cette campagne "
            f"({campagne.attestation_jours_requis} jour(s) de participation)."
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
