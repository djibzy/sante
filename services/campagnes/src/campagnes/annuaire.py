"""L'annuaire des bénévoles, côté règles : remplir une fiche, la créer, la retrouver par son
numéro, importer une liste, la vider à la demande de la personne.

Une fiche a huit champs de coordination. Un seul compte écrit dans l'annuaire : chaque route qui
appelle ces fonctions le vérifie d'abord (`acces.exiger_editeur`).
"""

import re
from collections.abc import Iterable
from typing import Any

from fastapi import HTTPException, Request, status
from pydantic import ValidationError
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from campagnes import acces, capacite, horloge, identite
from campagnes.acces import Contexte
from campagnes.config import ParametresCampagnes
from campagnes.models import Affectation, Membre, Profil, ReleveDigital
from campagnes.referentiel import (
    LIBELLES_DISPONIBILITE,
    Disponibilite,
    StatutDemande,
    StatutMembre,
    StatutMission,
)
from campagnes.schemas import LigneImport, ProfilEntree
from socle.telephones import NumeroInvalide, normaliser_telephone

PLEIN = "L'annuaire a atteint son nombre maximal de fiches."
# Ce qui reste d'une fiche vidée : de quoi lire ses missions passées, sans désigner personne.
EFFACEE = ("Fiche", "effacée")
A_VENIR = (StatutMission.PROPOSEE, StatutMission.ACCEPTEE, StatutMission.BRIEFEE)


def _invalide(message: str) -> HTTPException:
    return HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, message)


def remplir(profil: Profil, donnees: ProfilEntree) -> None:
    disponibilites = [d.value for d in donnees.disponibilites]
    if len(set(disponibilites)) != len(disponibilites) or (
        Disponibilite.INDISPONIBLE in disponibilites and len(disponibilites) > 1
    ):
        raise _invalide("Choisissez des disponibilités cohérentes dans la liste proposée.")
    telephone = ""
    if donnees.telephone:
        try:
            telephone = normaliser_telephone(donnees.telephone)
        except NumeroInvalide as exc:
            raise _invalide("Téléphone de coordination invalide.") from exc
    profil.prenom, profil.nom, profil.telephone = donnees.prenom, donnees.nom, telephone
    profil.zone, profil.equipe, profil.role = donnees.zone, donnees.equipe, donnees.role
    profil.disponibilites = disponibilites
    profil.statut_demande = donnees.statut_demande


async def creer(
    session: AsyncSession,
    ctx: Contexte,
    request: Request,
    parametres: ParametresCampagnes,
    donnees: ProfilEntree,
    *,
    origine: str = "",
) -> Profil:
    """Crée une fiche et compte une place de plus. La transaction est celle de l'appelant."""
    profil = Profil(cree_par=ctx.compte_id)
    remplir(profil, donnees)
    await capacite.reserver(session, "profils", parametres.profils_max, PLEIN)
    session.add(profil)
    await session.flush()
    details = {"origine": origine} if origine else None
    acces.tracer(session, ctx, request, "profil.cree", "profil", profil.id, details)
    return profil


async def par_numero(session: AsyncSession, numeros: Iterable[str]) -> dict[str, Profil]:
    """Pour chaque numéro, la fiche qui le porte — si elle est seule à le porter et qu'aucun
    compte actif n'y est déjà lié. Deux fiches pour un même numéro : aucune n'est proposée."""
    voulus = {n for n in numeros if n}
    if not voulus:
        return {}
    liees = select(Membre.profil_id).where(
        Membre.profil_id.is_not(None), Membre.statut == StatutMembre.ACTIF
    )
    fiches = await session.scalars(
        select(Profil).where(
            Profil.telephone.in_(voulus), Profil.efface_le.is_(None), Profil.id.not_in(liees)
        )
    )
    trouvees: dict[str, Profil] = {}
    doubles: set[str] = set()
    for fiche in fiches:
        if fiche.telephone in trouvees:
            doubles.add(fiche.telephone)
        trouvees[fiche.telephone] = fiche
    return {numero: fiche for numero, fiche in trouvees.items() if numero not in doubles}


# --- Importer une liste ------------------------------------------------------------------------

_SEPARATEURS = re.compile(r"[,;/|+]|\bet\b")
_DISPONIBILITES = {
    **{libelle.lower(): cle for cle, libelle in LIBELLES_DISPONIBILITE.items()},
    **{cle.value: cle for cle in Disponibilite},
    "apres-midi": Disponibilite.APRES_MIDI,
    "après midi": Disponibilite.APRES_MIDI,
    "apres midi": Disponibilite.APRES_MIDI,
    "weekend": Disponibilite.WEEK_END,
    "week end": Disponibilite.WEEK_END,
}


def _disponibilites(texte: str) -> list[Disponibilite]:
    """« Matin, soir » ou « matin / week-end » : les disponibilités de la liste fermée."""
    lues: list[Disponibilite] = []
    for morceau in _SEPARATEURS.split(texte.lower()):
        mot = morceau.strip()
        if not mot:
            continue
        if mot not in _DISPONIBILITES:
            raise ValueError(f"disponibilité inconnue : « {morceau.strip()} »")
        if _DISPONIBILITES[mot] not in lues:
            lues.append(_DISPONIBILITES[mot])
    return lues


def _lire(ligne: LigneImport, statut: StatutDemande) -> ProfilEntree:
    try:
        return ProfilEntree(
            prenom=ligne.prenom,
            nom=ligne.nom,
            telephone=ligne.telephone,
            zone=ligne.zone,
            equipe=ligne.equipe,
            disponibilites=_disponibilites(ligne.disponibilites),
            role=ligne.role,
            statut_demande=statut,
        )
    except ValidationError as exc:
        champ = ".".join(str(c) for c in exc.errors()[0]["loc"]) or "ligne"
        raise ValueError(f"{champ} : valeur absente, trop longue ou non admise") from exc


async def importer(
    session: AsyncSession,
    ctx: Contexte,
    request: Request,
    parametres: ParametresCampagnes,
    lignes: list[LigneImport],
    statut: StatutDemande,
) -> dict[str, Any]:
    """Crée une fiche par ligne valide. Une ligne en erreur ou en double est signalée et
    laissée de côté ; les autres entrent. Un numéro déjà dans l'annuaire n'est pas recréé."""
    erreurs: list[dict[str, Any]] = []
    a_creer: list[tuple[int, ProfilEntree, Profil]] = []
    numeros: dict[str, int] = {}
    for rang, ligne in enumerate(lignes, start=1):
        try:
            donnees = _lire(ligne, statut)
            fiche = Profil(cree_par=ctx.compte_id)
            remplir(fiche, donnees)
        except ValueError as exc:
            erreurs.append({"ligne": rang, "message": str(exc)})
            continue
        except HTTPException as exc:
            erreurs.append({"ligne": rang, "message": str(exc.detail)})
            continue
        if fiche.telephone and fiche.telephone in numeros:
            erreurs.append(
                {"ligne": rang, "message": f"même numéro que la ligne {numeros[fiche.telephone]}"}
            )
            continue
        if fiche.telephone:
            numeros[fiche.telephone] = rang
        a_creer.append((rang, donnees, fiche))

    deja = set()
    if numeros:
        deja = set(
            await session.scalars(
                select(Profil.telephone).where(
                    Profil.telephone.in_(numeros), Profil.efface_le.is_(None)
                )
            )
        )
    doublons = [rang for rang, _, fiche in a_creer if fiche.telephone in deja]
    nouvelles = [fiche for _, _, fiche in a_creer if fiche.telephone not in deja]
    if nouvelles:
        await capacite.reserver(session, "profils", parametres.profils_max, PLEIN, len(nouvelles))
        session.add_all(nouvelles)
        await session.flush()
        acces.tracer(
            session, ctx, request, "profil.import", "annuaire", "import",
            {"fiches": len(nouvelles), "doublons": len(doublons), "erreurs": len(erreurs)},
        )  # fmt: skip
    return {
        "creees": len(nouvelles),
        "doublons": doublons,
        "erreurs": erreurs,
        "total": await capacite.valeur(session, "profils"),
    }


# --- Vider ou effacer une fiche ----------------------------------------------------------------


async def effacer(session: AsyncSession, profil: Profil) -> dict[str, Any]:
    """Efface une fiche à la demande de la personne.

    Sans mission, la fiche disparaît. Avec des missions, elle est vidée : ses champs sont
    remplacés, ses missions à venir annulées, celles du passé restent sans nom (les totaux de la
    campagne ne changent pas). Les accès qui y étaient liés en sont détachés ; c'est à
    l'appelant de les avoir retirés ou de les effacer."""
    await session.execute(
        update(Membre).where(Membre.profil_id == profil.id).values(profil_id=None)
    )
    await identite.oublier_profil(session, profil.id)
    missions = list(
        await session.scalars(
            select(Affectation).where(Affectation.profil_id == profil.id).with_for_update()
        )
    )
    if not missions:
        await session.delete(profil)
        await capacite.liberer(session, "profils")
        return {"fiche": "effacee", "missions_annulees": 0}
    aujourd_hui = horloge.aujourd_hui()
    # Une publication déjà déclarée est faite : sa mission reste, avec ses compteurs.
    declarees = set(
        await session.scalars(
            select(ReleveDigital.affectation_id).where(
                ReleveDigital.affectation_id.in_([m.id for m in missions])
            )
        )
    )
    annulees = 0
    for mission in missions:
        a_venir = mission.jour is None or mission.jour >= aujourd_hui
        if mission.statut in A_VENIR and a_venir and mission.id not in declarees:
            mission.statut = StatutMission.ANNULEE
            mission.revision += 1
            annulees += 1
    profil.prenom, profil.nom = EFFACEE
    profil.telephone = profil.zone = profil.equipe = profil.role = ""
    profil.disponibilites = []
    profil.statut_demande = StatutDemande.REFUSEE
    profil.efface_le = horloge.maintenant()
    profil.revision += 1
    return {"fiche": "videe", "missions_annulees": annulees}
