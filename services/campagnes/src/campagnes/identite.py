"""L'identité d'une campagne (logo, couleur, slogan) et ses attestations : un numéro par bénévole
et par campagne, gardé d'un téléchargement à l'autre, vérifiable en ligne par le QR code imprimé
sur le document.

La vérification publique ne dit que ce que le papier montre déjà : la campagne, la date, et le
prénom suivi de l'initiale du nom. Rien d'autre (ni téléphone, ni missions).
"""

from datetime import date
from pathlib import Path
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from campagnes import documents, fichiers, horloge
from campagnes.config import ParametresCampagnes
from campagnes.models import AttestationEmise, Campagne, Fichier, LogoAttestation, Profil
from campagnes.referentiel import RoleLogo
from socle import uuid7

# « AT-101-3F9A2C71 » : la campagne, puis huit signes tirés au hasard.
FORMAT_NUMERO = r"AT-\d{1,9}-[0-9A-F]{8}"


async def logo(session: AsyncSession, campagne: Campagne) -> Fichier | None:
    """Le fichier du logo, s'il est toujours là et reste une image de cette campagne."""
    if campagne.logo_id is None:
        return None
    fichier = await session.get(Fichier, campagne.logo_id)
    if fichier is None or fichier.campagne_id != campagne.id:
        return None
    return fichier if fichier.type_mime.startswith("image/") else None


def _lire(chemin: Path) -> bytes | None:
    return chemin.read_bytes() if chemin.is_file() else None


async def logos(
    session: AsyncSession, campagne: Campagne
) -> list[tuple[LogoAttestation, Fichier | None]]:
    """Les logos de plus de l'attestation, dans leur ordre, chacun avec son image si elle est
    toujours une image de cette campagne."""
    lignes = list(
        await session.scalars(
            select(LogoAttestation)
            .where(LogoAttestation.campagne_id == campagne.id)
            .order_by(LogoAttestation.position, LogoAttestation.id)
        )
    )
    images = {
        f.id: f
        for f in await session.scalars(
            select(Fichier).where(
                Fichier.id.in_([ligne.fichier_id for ligne in lignes]),
                Fichier.campagne_id == campagne.id,
                Fichier.type_mime.startswith("image/"),
            )
        )
    }
    return [(ligne, images.get(ligne.fichier_id)) for ligne in lignes]


async def contenu_image(fichier: Fichier | None, parametres: ParametresCampagnes) -> bytes | None:
    if fichier is None:
        return None
    cible = fichiers.chemin(fichiers.dossier(parametres), fichier)
    return await run_in_threadpool(_lire, cible)


async def document(
    session: AsyncSession, campagne: Campagne, parametres: ParametresCampagnes
) -> documents.Identite:
    contenu = await contenu_image(await logo(session, campagne), parametres)
    porteur: documents.Logo | None = None
    theme: bytes | None = None
    partenaires: list[documents.Logo] = []
    for ligne, fichier in await logos(session, campagne):
        image = await contenu_image(fichier, parametres)
        if image is None:
            continue
        if ligne.role == RoleLogo.PORTEUR:
            porteur = documents.Logo(ligne.nom, image)
        elif ligne.role == RoleLogo.THEME:
            theme = image
        elif ligne.accord:  # un partenaire ne paraît qu'après son accord écrit
            partenaires.append(documents.Logo(ligne.nom, image))
    return documents.Identite(
        couleur=documents.couleur_rgb(campagne.couleur),
        slogan=campagne.slogan,
        logo=contenu,
        porteur=porteur,
        theme=theme,
        partenaires=tuple(partenaires),
    )


def adresse_verification(parametres: ParametresCampagnes, numero: str) -> str:
    """Où vérifier une attestation ; vide si l'adresse du site n'est pas réglée."""
    if not parametres.adresse_site:
        return ""
    return f"{parametres.adresse_site.rstrip('/')}/verifier/{numero}"


async def emettre(
    session: AsyncSession, campagne: Campagne, profil: Profil, *, verrou: bool = True
) -> AttestationEmise:
    """L'attestation de ce bénévole pour cette campagne : la même à chaque téléchargement (même
    numéro), datée du jour où elle est remise."""
    requete = select(AttestationEmise).where(
        AttestationEmise.campagne_id == campagne.id, AttestationEmise.profil_id == profil.id
    )
    if verrou:
        requete = requete.with_for_update()
    emise = await session.scalar(requete)
    aujourd_hui = horloge.aujourd_hui()
    titulaire = f"{profil.prenom} {profil.nom}".strip()
    if emise is None:
        emise = AttestationEmise(
            numero=f"AT-{campagne.numero}-{uuid7().hex[-8:].upper()}",
            campagne_id=campagne.id,
            profil_id=profil.id,
            titulaire=titulaire,
            premiere_le=aujourd_hui,
            emise_le=aujourd_hui,
            emissions=1,
        )
        session.add(emise)
    else:
        emise.titulaire = titulaire
        emise.emise_le = aujourd_hui
        emise.emissions += 1
    await session.flush()
    return emise


def attestation(
    campagne: Campagne,
    profil_nom: str,
    numero: str,
    emise_le: date,
    participation: dict[str, Any],
    identite_: documents.Identite,
    parametres: ParametresCampagnes,
    *,
    exemple: bool = False,
) -> documents.Attestation:
    return documents.Attestation(
        numero=numero,
        emetteur=parametres.nom_service,
        benevole=profil_nom,
        campagne=campagne.nom,
        reference=campagne.reference,
        debut=campagne.debut_le,
        fin=campagne.fin_le,
        commune=campagne.commune,
        participation=participation,
        emise_le=emise_le,
        identite=identite_,
        signataire_nom=campagne.signataire_nom,
        signataire_fonction=campagne.signataire_fonction,
        relecteur=campagne.relecteur_clinique if campagne.validation_medicale else "",
        verification="" if exemple else adresse_verification(parametres, numero),
        exemple=exemple,
    )


def titulaire_public(titulaire: str) -> str:
    """« Aminata Traoré » → « Aminata T. » : assez pour reconnaître le papier présenté."""
    morceaux = titulaire.split()
    if not morceaux:
        return ""
    if len(morceaux) == 1:
        return morceaux[0]
    return f"{morceaux[0]} {morceaux[-1][0].upper()}."


async def oublier_profil(session: AsyncSession, profil_id: Any) -> None:
    """La fiche s'efface : ses attestations gardent leur numéro, plus son nom."""
    await session.execute(
        update(AttestationEmise)
        .where(AttestationEmise.profil_id == profil_id)
        .values(titulaire="", profil_id=None)
    )


async def oublier_campagne(session: AsyncSession, campagne: Campagne) -> int:
    """Fin de conservation : les attestations de la campagne restent vérifiables, sans nom."""
    resultat = await session.execute(
        update(AttestationEmise)
        .where(AttestationEmise.campagne_id == campagne.id, AttestationEmise.titulaire != "")
        .values(titulaire="", profil_id=None)
    )
    return int(getattr(resultat, "rowcount", 0) or 0)
