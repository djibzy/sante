"""Répertoire des journées et semaines mondiales qui servent d'appui à une campagne de santé.

Les dates sont celles qui reviennent chaque année (OMS, Nations unies). Le thème change d'une
année à l'autre et quelques dates sont fixées par un jour de la semaine : à vérifier auprès de
l'organisation qui porte la journée avant de bâtir une campagne dessus.
"""

from dataclasses import dataclass
from datetime import date
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from campagnes.acces import Contexte
from campagnes.models import Campagne, Reglage

MOIS = (
    "janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre",
    "octobre", "novembre", "décembre",
)  # fmt: skip
MALADIES = "Maladies"
PREVENTION = "Prévention"
FEMMES = "Femmes et enfants"
MENTALE = "Santé mentale"
SOINS = "Accès aux soins"
THEMES = (MALADIES, PREVENTION, FEMMES, MENTALE, SOINS)
# Réglage de l'instance : les journées que l'équipe a retenues pour ses campagnes.
RETENUES = "journees_retenues"
# Au plus tant de campagnes rappelées par journée, les plus récentes d'abord.
CAMPAGNES_PAR_JOURNEE = 5


@dataclass(frozen=True)
class Journee:
    cle: str
    mois: int
    jour: int | None  # vide : une semaine, un mois, une date qui suit le calendrier
    repere: int  # le jour du mois retenu pour le compte à rebours
    date: str
    nom: str
    theme: str


def _j(cle: str, mois: int, jour: int, date_dite: str, nom: str, theme: str) -> Journee:
    return Journee(cle, mois, jour, jour, date_dite, nom, theme)


def _s(cle: str, mois: int, repere: int, date_dite: str, nom: str, theme: str) -> Journee:
    return Journee(cle, mois, None, repere, date_dite, nom, theme)


# fmt: off
JOURNEES: tuple[Journee, ...] = (
    _j("mtn", 1, 30, "30 janvier", "Journée mondiale des maladies tropicales négligées", MALADIES),
    _j("cancer", 2, 4, "4 février", "Journée mondiale contre le cancer", MALADIES),
    _j(
        "mgf", 2, 6, "6 février",
        "Journée de tolérance zéro à l'égard des mutilations génitales féminines", FEMMES,
    ),
    _j("zero-discrimination", 3, 1, "1er mars", "Journée zéro discrimination", SOINS),
    _j("audition", 3, 3, "3 mars", "Journée mondiale de l'audition", MALADIES),
    _j("femmes", 3, 8, "8 mars", "Journée internationale des femmes", FEMMES),
    _j(
        "tuberculose", 3, 24, "24 mars", "Journée mondiale de lutte contre la tuberculose",
        MALADIES,
    ),
    _j("sante", 4, 7, "7 avril", "Journée mondiale de la santé", SOINS),
    _j("paludisme", 4, 25, "25 avril", "Journée mondiale de lutte contre le paludisme", MALADIES),
    _s(
        "vaccination", 4, 24, "Dernière semaine d'avril", "Semaine mondiale de la vaccination",
        PREVENTION,
    ),
    _j("hygiene-mains", 5, 5, "5 mai", "Journée mondiale de l'hygiène des mains", PREVENTION),
    _j("sage-femme", 5, 5, "5 mai", "Journée internationale de la sage-femme", FEMMES),
    _j("infirmieres", 5, 12, "12 mai", "Journée internationale des infirmières", SOINS),
    _j("hygiene-menstruelle", 5, 28, "28 mai", "Journée de l'hygiène menstruelle", FEMMES),
    _j("sans-tabac", 5, 31, "31 mai", "Journée mondiale sans tabac", PREVENTION),
    _j("donneur-sang", 6, 14, "14 juin", "Journée mondiale du donneur de sang", PREVENTION),
    _j(
        "drepanocytose", 6, 19, "19 juin",
        "Journée mondiale de sensibilisation à la drépanocytose", MALADIES,
    ),
    _j(
        "drogues", 6, 26, "26 juin",
        "Journée internationale contre l'abus et le trafic de drogues", PREVENTION,
    ),
    _j("population", 7, 11, "11 juillet", "Journée mondiale de la population", FEMMES),
    _j("hepatite", 7, 28, "28 juillet", "Journée mondiale contre l'hépatite", MALADIES),
    _s(
        "allaitement", 8, 1, "Du 1er au 7 août", "Semaine mondiale de l'allaitement maternel",
        FEMMES,
    ),
    _j("suicide", 9, 10, "10 septembre", "Journée mondiale de prévention du suicide", MENTALE),
    _j(
        "securite-patients", 9, 17, "17 septembre",
        "Journée mondiale de la sécurité des patients", SOINS,
    ),
    _j("contraception", 9, 26, "26 septembre", "Journée mondiale de la contraception", FEMMES),
    _j("rage", 9, 28, "28 septembre", "Journée mondiale contre la rage", MALADIES),
    _j("coeur", 9, 29, "29 septembre", "Journée mondiale du cœur", MALADIES),
    _s(
        "octobre-rose", 10, 1, "Tout le mois d'octobre",
        "Octobre rose : sensibilisation au cancer du sein", MALADIES,
    ),
    _j("sante-mentale", 10, 10, "10 octobre", "Journée mondiale de la santé mentale", MENTALE),
    _j("lavage-mains", 10, 15, "15 octobre", "Journée mondiale du lavage des mains", PREVENTION),
    _j("alimentation", 10, 16, "16 octobre", "Journée mondiale de l'alimentation", PREVENTION),
    _j("polio", 10, 24, "24 octobre", "Journée mondiale contre la poliomyélite", MALADIES),
    _j("pneumonie", 11, 12, "12 novembre", "Journée mondiale de la pneumonie", MALADIES),
    _j("diabete", 11, 14, "14 novembre", "Journée mondiale du diabète", MALADIES),
    _j("prematurite", 11, 17, "17 novembre", "Journée mondiale de la prématurité", FEMMES),
    _s(
        "antimicrobiens", 11, 18, "Du 18 au 24 novembre",
        "Semaine mondiale pour un bon usage des antimicrobiens", PREVENTION,
    ),
    _j("toilettes", 11, 19, "19 novembre", "Journée mondiale des toilettes", PREVENTION),
    _j(
        "violences-femmes", 11, 25, "25 novembre",
        "Journée pour l'élimination de la violence à l'égard des femmes (16 jours d'activisme)",
        FEMMES,
    ),
    _j("sida", 12, 1, "1er décembre", "Journée mondiale de lutte contre le sida", MALADIES),
    _j(
        "handicap", 12, 3, "3 décembre", "Journée internationale des personnes handicapées", SOINS
    ),
    _j("csu", 12, 12, "12 décembre", "Journée de la couverture sanitaire universelle", SOINS),
)
# fmt: on
PAR_CLE = {j.cle: j for j in JOURNEES}
NOTE = (
    "Dates qui reviennent chaque année. Le thème de l'année, et parfois la date, se vérifient "
    "auprès de l'OMS ou de l'organisation qui porte la journée."
)


def date_en(journee: Journee, annee: int) -> date:
    return date(annee, journee.mois, journee.repere)


def prochaine(journee: Journee, aujourd_hui: date) -> date:
    """La prochaine fois que la journée revient : aujourd'hui compte encore."""
    cette_annee = date_en(journee, aujourd_hui.year)
    return cette_annee if cette_annee >= aujourd_hui else date_en(journee, aujourd_hui.year + 1)


def _couvre(campagne: Campagne, journee: Journee) -> int | None:
    """L'année où la période de la campagne couvre la journée, la plus récente ; sinon rien."""
    debut, fin = campagne.debut_le, campagne.fin_le
    if debut is None or fin is None:
        return None
    for annee in range(fin.year, debut.year - 1, -1):
        if debut <= date_en(journee, annee) <= fin:
            return annee
    return None


async def retenues(session: AsyncSession) -> set[str]:
    reglage = await session.get(Reglage, RETENUES)
    return {c for c in (reglage.valeur.get("cles", []) if reglage else []) if c in PAR_CLE}


async def retenir(session: AsyncSession, cle: str, retenue: bool) -> bool:
    """Retient ou écarte une journée ; vrai si quelque chose a changé."""
    reglage = await session.get(Reglage, RETENUES, with_for_update=True)
    avant = set(reglage.valeur.get("cles", [])) if reglage else set()
    apres = avant | {cle} if retenue else avant - {cle}
    if apres == avant:
        return False
    valeur = {"cles": sorted(apres)}
    if reglage is None:
        session.add(Reglage(cle=RETENUES, valeur=valeur))
    else:
        reglage.valeur = valeur
    return True


async def repertoire(session: AsyncSession, ctx: Contexte, aujourd_hui: date) -> dict[str, Any]:
    """Les journées, de la plus proche à la plus lointaine, avec les campagnes du périmètre dont
    la période couvrait la date."""
    requete = (
        select(Campagne)
        .where(Campagne.debut_le.is_not(None), Campagne.fin_le.is_not(None))
        .order_by(Campagne.debut_le.desc())
        .limit(500)
    )
    if not ctx.toutes_campagnes:
        requete = requete.where(Campagne.id.in_(ctx.campagnes))
    campagnes = list(await session.scalars(requete))
    choisies = await retenues(session)
    lignes = []
    for j in JOURNEES:
        suivante = prochaine(j, aujourd_hui)
        liees: list[dict[str, Any]] = []
        for c in campagnes:
            annee = _couvre(c, j)
            if annee is not None and len(liees) < CAMPAGNES_PAR_JOURNEE:
                liees.append({"reference": c.reference, "nom": c.nom, "annee": annee})
        lignes.append(
            {
                "cle": j.cle,
                "mois": j.mois,
                "nom_mois": MOIS[j.mois - 1],
                "jour": j.jour,
                "date": j.date,
                "nom": j.nom,
                "theme": j.theme,
                "prochaine": suivante,
                "dans_jours": (suivante - aujourd_hui).days,
                "retenue": j.cle in choisies,
                "campagnes": liees,
            }
        )
    return {"journees": lignes, "themes": list(THEMES), "note": NOTE}
