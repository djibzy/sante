"""Les indicateurs d'une campagne : une définition, une source, une cible, une valeur par semaine.

Un indicateur se saisit (statistiques du compte officiel, feuilles de comptage) ou se calcule
sur ce que l'outil sait déjà (contenus publiés, séances tenues, bénévoles formés…). C'est
toujours un total. Un indicateur qui compte des personnes ne garde pas un nombre de 0 à 4 :
« moins de 5 ». Un indicateur ne compte jamais des résultats de test, des diagnostics ou des
statuts : le libellé est contrôlé, et la règle est dite à l'écran.

Les semaines sont celles de la campagne : S1 commence le jour de son début ; 0 désigne ce qui
précède. Quand les données nominatives d'une campagne sont effacées, le tableau est figé avec
son bilan.
"""

import re
from collections import Counter
from datetime import date, timedelta
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import Date, case, cast, func, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from campagnes import diffusion, horloge
from campagnes.comptages import MESSAGE_PETIT, PETIT, SEUIL, Cumul, composer, decomposer
from campagnes.models import (
    Activite,
    Affectation,
    Campagne,
    Indicateur,
    ReleveDigital,
    ValeurIndicateur,
)
from campagnes.referentiel import (
    LIBELLES_CALCUL,
    LIBELLES_NIVEAU,
    Calcul,
    Genre,
    ModeCumul,
    NatureActivite,
    Niveau,
    Presence,
    StatutActivite,
    StatutMission,
    StatutReleve,
)
from campagnes.schemas import IndicateurEntree, ValeurSemaine

SEMAINES_MAX = 104
# Après la fin : les compteurs des réseaux bougent encore quelques semaines.
SEMAINES_APRES = 4
REGLE = (
    "Un indicateur est un total : jamais une personne, jamais un résultat de test, un "
    "diagnostic ou un statut."
)
# Des mots qui annoncent un résultat ou un état de santé : un tel indicateur n'a pas sa place
# ici, même en total (règle du dépôt : aucune donnée de santé hors du service d'orientation).
_RESULTAT = re.compile(
    r"s[ée]roposit|s[ée]ron[ée]gat|s[ée]rolog|charge virale|diagnosti|sous traitement|"
    r"(tests?|d[ée]pistages?|cas|personnes?) (positi|n[ée]gati)|positi(f|ve)s? au|"
    r"r[ée]sultats? (de |des |du |d')?(tests?|d[ée]pistages?|analyses?)|"
    r"statut (vih|s[ée]ro)|infect[ée]e?s?\b|malades?\b",
    re.IGNORECASE,
)
Cellule = dict[str, Any]
# « GROUP BY 1 » : la même expression écrite deux fois, avec ses paramètres, ne serait pas
# reconnue comme identique par PostgreSQL.
PREMIERE = text("1")


def controler_le_texte(*textes: str) -> None:
    """Refuse un indicateur qui compterait des résultats, des diagnostics ou des statuts."""
    if any(_RESULTAT.search(texte) for texte in textes):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "Un indicateur ne compte ni résultats de test, ni diagnostics, ni statuts, même en "
            "total : seulement ce que la campagne fait (publications, séances, participations, "
            "personnes orientées).",
        )


# --- Les semaines de la campagne ---------------------------------------------------------------


def semaines(campagne: Campagne) -> list[dict[str, Any]]:
    """S1 commence le jour du début ; quelques semaines suivent la fin, pour les compteurs
    qui bougent encore. Sans dates, pas de semaines."""
    debut, fin = campagne.debut_le, campagne.fin_le
    if not (debut and fin):
        return []
    nombre = min((fin - debut).days // 7 + 1 + SEMAINES_APRES, SEMAINES_MAX)
    return [
        {
            "numero": numero,
            "libelle": f"S{numero}",
            "debut": (debut + timedelta(days=7 * (numero - 1))).isoformat(),
            "fin": (debut + timedelta(days=7 * numero - 1)).isoformat(),
            "apres": debut + timedelta(days=7 * (numero - 1)) > fin,
        }
        for numero in range(1, nombre + 1)
    ]


def semaine_du(campagne: Campagne, jour: date) -> int | None:
    """Le numéro de la semaine de ce jour (0 avant le début) ; rien si la campagne n'a pas de
    dates."""
    if campagne.debut_le is None:
        return None
    return max((jour - campagne.debut_le).days // 7 + 1, 0)


def _semaine(colonne: Any, debut: date) -> Any:
    """En SQL : le numéro de semaine d'une colonne de date (0 avant le début). La division
    entière de PostgreSQL arrondit vers zéro : les jours d'avant le début sont traités à part."""
    return case((colonne < debut, 0), else_=(colonne - debut) // 7 + 1)


# --- Les calculs --------------------------------------------------------------------------------


def _exacte(valeur: int) -> Cellule:
    return {"valeur": valeur, "affichage": str(valeur)}


def _dire(cumul: Cumul) -> Cellule:
    """Une somme telle qu'elle peut se dire : exacte, « au moins N », ou « moins de 5 »."""
    vue = cumul.vue()
    if vue["exact"]:
        return _exacte(vue["valeur"])
    if cumul.connus == 0:
        return {"valeur": None, "affichage": "–"}
    if cumul.somme > 0:
        return {"valeur": None, "affichage": f"au moins {cumul.somme}"}
    return {"valeur": None, "affichage": f"moins de {SEUIL * max(cumul.petits, 1)}"}


async def _comptes(session: AsyncSession, requete: Any) -> tuple[dict[int, Cellule], int]:
    """Pour une requête (semaine, nombre) : les cellules par semaine et le nombre sans date."""
    cellules: dict[int, Cellule] = {}
    sans_date = 0
    for semaine, nombre in await session.execute(requete):
        if semaine is None:
            sans_date += nombre
        else:
            cellules[int(semaine)] = _exacte(nombre)
    return cellules, sans_date


async def _calculer(
    session: AsyncSession, campagne: Campagne, calcul: Calcul
) -> tuple[dict[int, Cellule], Cellule, int]:
    """Les valeurs par semaine, le total et le nombre d'éléments sans date d'un indicateur
    calculé. Sans date de début, tout est « sans date » : seul le total se lit."""
    debut = campagne.debut_le or date(1970, 1, 1)
    dates_connues = campagne.debut_le is not None

    def semaine(colonne: Any) -> Any:
        return _semaine(colonne, debut) if dates_connues else cast(None, Date)

    if calcul == Calcul.PARTICIPATIONS:
        par_semaine: dict[int, Cumul] = {}
        total = Cumul()
        activites = await session.scalars(
            select(Activite).where(
                Activite.campagne_id == campagne.id,
                Activite.nature == NatureActivite.TERRAIN,
                Activite.statut == StatutActivite.REALISEE,
            )
        )
        for activite in activites:
            observe = composer(activite.observe, activite.observe_petit)
            total.ajouter(observe)
            numero = semaine_du(campagne, activite.jour) if activite.jour else None
            if numero is not None:
                par_semaine.setdefault(numero, Cumul()).ajouter(observe)
        return {n: _dire(c) for n, c in par_semaine.items()}, _dire(total), 0

    if calcul == Calcul.BENEVOLES_FORMES:
        presents = (
            Affectation.campagne_id == campagne.id,
            Activite.nature == NatureActivite.FORMATION,
            Affectation.presence == Presence.PRESENT,
        )
        cellules, sans_date = await _comptes(
            session,
            select(semaine(Activite.jour), func.count(func.distinct(Affectation.profil_id)))
            .join(Activite, Activite.id == Affectation.activite_id)
            .where(*presents)
            .group_by(PREMIERE),
        )
        # Une personne présente à deux formations n'est formée qu'une fois.
        formes = await session.scalar(
            select(func.count(func.distinct(Affectation.profil_id)))
            .join(Activite, Activite.id == Affectation.activite_id)
            .where(*presents)
        )
        return cellules, _exacte(formes or 0), sans_date

    if calcul == Calcul.CONTENUS_PUBLIES:
        jours = (await diffusion.lire(session, [campagne])).jours.values()
        par_numero = Counter(semaine_du(campagne, j) for j in jours)
        sans_date = par_numero.pop(None, 0)
        return (
            {numero: _exacte(n) for numero, n in par_numero.items() if numero is not None},
            _exacte(len(jours)),
            sans_date,
        )
    if calcul in (Calcul.DIRECTS_TENUS, Calcul.SEANCES_TENUES):
        nature = NatureActivite.DIRECT if calcul == Calcul.DIRECTS_TENUS else NatureActivite.TERRAIN
        requete = (
            select(semaine(Activite.jour), func.count())
            .where(
                Activite.campagne_id == campagne.id,
                Activite.nature == nature,
                Activite.statut == StatutActivite.REALISEE,
            )
            .group_by(PREMIERE)
        )
    elif calcul == Calcul.MISSIONS_REALISEES:
        requete = (
            select(semaine(Affectation.jour), func.count())
            .where(
                Affectation.campagne_id == campagne.id,
                Affectation.genre == Genre.PHYSIQUE,
                Affectation.statut == StatutMission.REALISEE,
            )
            .group_by(PREMIERE)
        )
    else:  # Calcul.PUBLICATIONS_DECLAREES : la règle des totaux du bilan digital
        jour = cast(ReleveDigital.publie_le, Date)
        requete = (
            select(semaine(jour), func.count())
            .where(
                ReleveDigital.campagne_id == campagne.id,
                or_(
                    ReleveDigital.statut != StatutReleve.REJETE,
                    ReleveDigital.approuve.is_not(None),
                ),
            )
            .group_by(PREMIERE)
        )
    cellules, sans_date = await _comptes(session, requete)
    somme = sum(c["valeur"] for c in cellules.values()) + sans_date
    return cellules, _exacte(somme), sans_date


def _saisies(indicateur: Indicateur) -> tuple[dict[int, Cellule], Cellule]:
    """Les valeurs saisies et leur total : somme des semaines, ou dernière valeur relevée."""
    cellules: dict[int, Cellule] = {}
    total = Cumul()
    derniere: Cellule = {"valeur": None, "affichage": "–"}
    for ligne in indicateur.valeurs:  # dans l'ordre des semaines
        if ligne.petit:
            cellule: Cellule = {"valeur": None, "affichage": PETIT}
        elif ligne.valeur is None:
            continue
        else:
            cellule = _exacte(ligne.valeur)
        cellules[ligne.semaine] = cellule
        total.ajouter(composer(ligne.valeur, ligne.petit))
        derniere = cellule
    if indicateur.cumul == ModeCumul.DERNIER:
        return cellules, derniere
    return cellules, _dire(total)


# --- Le tableau ---------------------------------------------------------------------------------


async def lister(session: AsyncSession, campagne: Campagne) -> list[Indicateur]:
    return list(
        await session.scalars(
            select(Indicateur)
            .where(Indicateur.campagne_id == campagne.id)
            .options(selectinload(Indicateur.valeurs))
            .order_by(Indicateur.position, Indicateur.id)
        )
    )


async def tableau(session: AsyncSession, campagne: Campagne) -> dict[str, Any]:
    """Les indicateurs, leurs valeurs par semaine et leur total. Rien que des nombres, des
    textes et des libellés : le résultat se garde tel quel avec le bilan figé."""
    lignes = []
    for indicateur in await lister(session, campagne):
        sans_date = 0
        if indicateur.calcul:
            valeurs, total, sans_date = await _calculer(
                session, campagne, Calcul(indicateur.calcul)
            )
        else:
            valeurs, total = _saisies(indicateur)
        atteint = None
        if indicateur.cible and total["valeur"] is not None:
            atteint = round(100 * total["valeur"] / indicateur.cible)
        lignes.append(
            {
                "id": str(indicateur.id),
                "code": indicateur.code,
                "libelle": indicateur.libelle,
                "definition": indicateur.definition,
                "source": indicateur.source,
                "niveau": indicateur.niveau,
                "libelle_niveau": LIBELLES_NIVEAU[Niveau(indicateur.niveau)],
                "calcul": indicateur.calcul,
                "libelle_calcul": LIBELLES_CALCUL[Calcul(indicateur.calcul)],
                "cumul": indicateur.cumul,
                "personnes": indicateur.personnes,
                "cible": indicateur.cible,
                "partage_partenaire": indicateur.partage_partenaire,
                "revision": indicateur.revision,
                "valeurs": {str(numero): cellule for numero, cellule in sorted(valeurs.items())},
                "total": total,
                "sans_date": sans_date,
                "atteint": atteint,
            }
        )
    en_cours = semaine_du(campagne, horloge.aujourd_hui())
    return {
        "semaines": semaines(campagne),
        "semaine_en_cours": en_cours,
        "indicateurs": lignes,
        "petit_nombre": PETIT,
        "regle": REGLE,
    }


async def lire(session: AsyncSession, campagne: Campagne) -> dict[str, Any]:
    """Le tableau tel qu'il se lit : figé avec le bilan si les données nominatives sont
    effacées (plusieurs calculs s'appuient sur des missions qui n'existent plus)."""
    fige = (campagne.bilan_fige or {}).get("indicateurs")
    if fige:
        resultat: dict[str, Any] = fige
        return resultat
    return await tableau(session, campagne)


# --- Écrire -------------------------------------------------------------------------------------


def _refus(code: int, message: str) -> HTTPException:
    return HTTPException(code, message)


def remplir(indicateur: Indicateur, donnees: IndicateurEntree) -> None:
    """Applique la saisie à l'indicateur. Un indicateur calculé n'a pas de valeurs saisies ; un
    indicateur qui se met à compter des personnes ne garde aucun nombre de 0 à 4."""
    controler_le_texte(donnees.libelle, donnees.definition, donnees.code)
    if donnees.calcul and indicateur.valeurs:
        raise _refus(
            status.HTTP_409_CONFLICT,
            "Cet indicateur a des valeurs saisies : effacez-les avant de le faire calculer.",
        )
    for champ in (
        "code", "libelle", "definition", "source", "niveau", "calcul", "cumul", "personnes",
        "cible", "partage_partenaire",
    ):  # fmt: skip
        setattr(indicateur, champ, getattr(donnees, champ))
    if indicateur.personnes:
        for ligne in indicateur.valeurs:
            if ligne.valeur is not None and ligne.valeur < SEUIL:
                ligne.valeur, ligne.petit = None, True


def enregistrer_valeurs(
    campagne: Campagne, indicateur: Indicateur, valeurs: list[ValeurSemaine], compte_id: Any
) -> None:
    """Pose, remplace ou efface la valeur de chaque semaine citée."""
    invalide = status.HTTP_422_UNPROCESSABLE_CONTENT
    if indicateur.calcul:
        raise _refus(
            status.HTTP_409_CONFLICT, "Cet indicateur se calcule seul : il ne se saisit pas."
        )
    derniere = len(semaines(campagne))
    if not derniere:
        raise _refus(
            status.HTTP_409_CONFLICT,
            "Donnez d'abord ses dates à la campagne : ses semaines en dépendent.",
        )
    citees = [v.semaine for v in valeurs]
    if len(set(citees)) != len(citees):
        raise _refus(invalide, "Une semaine figure deux fois dans la saisie.")
    existantes = {ligne.semaine: ligne for ligne in indicateur.valeurs}
    for saisie in valeurs:
        if saisie.semaine > derniere:
            raise _refus(
                invalide, f"La semaine {saisie.semaine} dépasse la campagne (S{derniere} au plus)."
            )
        ligne = existantes.get(saisie.semaine)
        if saisie.valeur is None:
            if ligne is not None:
                indicateur.valeurs.remove(ligne)
            continue
        if indicateur.personnes and isinstance(saisie.valeur, int) and saisie.valeur < SEUIL:
            raise _refus(invalide, MESSAGE_PETIT)
        if not indicateur.personnes and saisie.valeur == PETIT:
            raise _refus(
                invalide,
                "« moins de 5 » ne s'emploie que pour un indicateur qui compte des personnes.",
            )
        if ligne is None:
            ligne = ValeurIndicateur(semaine=saisie.semaine)
            indicateur.valeurs.append(ligne)
        ligne.valeur, ligne.petit = decomposer(saisie.valeur)
        ligne.saisi_par, ligne.saisi_le = compte_id, horloge.maintenant()
