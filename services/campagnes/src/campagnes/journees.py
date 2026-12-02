"""Répertoire des journées et semaines mondiales qui servent d'appui à une campagne de santé.

Les dates sont celles qui reviennent chaque année (OMS, Nations unies). Le thème change d'une
année à l'autre et quelques dates sont fixées par un jour de la semaine : à vérifier auprès de
l'organisation qui porte la journée avant de bâtir une campagne dessus.
"""

from typing import Any

MOIS = (
    "janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre",
    "octobre", "novembre", "décembre",
)  # fmt: skip
# (mois, jour ou rien, date dite, nom)
JOURNEES: tuple[tuple[int, int | None, str, str], ...] = (
    (1, 30, "30 janvier", "Journée mondiale des maladies tropicales négligées"),
    (2, 4, "4 février", "Journée mondiale contre le cancer"),
    (2, 6, "6 février", "Journée de tolérance zéro à l'égard des mutilations génitales féminines"),
    (3, 1, "1er mars", "Journée zéro discrimination"),
    (3, 3, "3 mars", "Journée mondiale de l'audition"),
    (3, 8, "8 mars", "Journée internationale des femmes"),
    (3, 24, "24 mars", "Journée mondiale de lutte contre la tuberculose"),
    (4, 7, "7 avril", "Journée mondiale de la santé"),
    (4, 25, "25 avril", "Journée mondiale de lutte contre le paludisme"),
    (4, None, "Dernière semaine d'avril", "Semaine mondiale de la vaccination"),
    (5, 5, "5 mai", "Journée mondiale de l'hygiène des mains"),
    (5, 5, "5 mai", "Journée internationale de la sage-femme"),
    (5, 12, "12 mai", "Journée internationale des infirmières"),
    (5, 28, "28 mai", "Journée de l'hygiène menstruelle"),
    (5, 31, "31 mai", "Journée mondiale sans tabac"),
    (6, 14, "14 juin", "Journée mondiale du donneur de sang"),
    (6, 19, "19 juin", "Journée mondiale de sensibilisation à la drépanocytose"),
    (6, 26, "26 juin", "Journée internationale contre l'abus et le trafic de drogues"),
    (7, 11, "11 juillet", "Journée mondiale de la population"),
    (7, 28, "28 juillet", "Journée mondiale contre l'hépatite"),
    (8, None, "Du 1er au 7 août", "Semaine mondiale de l'allaitement maternel"),
    (9, 10, "10 septembre", "Journée mondiale de prévention du suicide"),
    (9, 17, "17 septembre", "Journée mondiale de la sécurité des patients"),
    (9, 26, "26 septembre", "Journée mondiale de la contraception"),
    (9, 28, "28 septembre", "Journée mondiale contre la rage"),
    (9, 29, "29 septembre", "Journée mondiale du cœur"),
    (10, None, "Tout le mois d'octobre", "Octobre rose : sensibilisation au cancer du sein"),
    (10, 10, "10 octobre", "Journée mondiale de la santé mentale"),
    (10, 15, "15 octobre", "Journée mondiale du lavage des mains"),
    (10, 16, "16 octobre", "Journée mondiale de l'alimentation"),
    (10, 24, "24 octobre", "Journée mondiale contre la poliomyélite"),
    (11, 12, "12 novembre", "Journée mondiale de la pneumonie"),
    (11, 14, "14 novembre", "Journée mondiale du diabète"),
    (11, 17, "17 novembre", "Journée mondiale de la prématurité"),
    (11, None, "Du 18 au 24 novembre", "Semaine mondiale pour un bon usage des antimicrobiens"),
    (11, 19, "19 novembre", "Journée mondiale des toilettes"),
    (
        11,
        25,
        "25 novembre",
        "Journée pour l'élimination de la violence à l'égard des femmes (16 jours d'activisme)",
    ),
    (12, 1, "1er décembre", "Journée mondiale de lutte contre le sida"),
    (12, 3, "3 décembre", "Journée internationale des personnes handicapées"),
    (12, 12, "12 décembre", "Journée de la couverture sanitaire universelle"),
)
NOTE = (
    "Dates qui reviennent chaque année. Le thème de l'année, et parfois la date, se vérifient "
    "auprès de l'OMS ou de l'organisation qui porte la journée."
)


def repertoire() -> dict[str, Any]:
    return {
        "journees": [
            {"mois": mois, "nom_mois": MOIS[mois - 1], "jour": jour, "date": quand, "nom": nom}
            for mois, jour, quand, nom in JOURNEES
        ],
        "note": NOTE,
    }
