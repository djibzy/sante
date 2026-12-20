"""Le niveau d'un bénévole dans une campagne, calculé à partir de ce qu'il a fait.

Rien n'est ajouté à sa fiche (huit champs, pas un de plus) : le niveau se recalcule à chaque
lecture à partir de ses missions et de ses relevés dans la campagne. Il sert à la coordination
pour classer, donner les missions d'abord aux plus fiables, et savoir qui relancer. Il ne dit rien
de la personne au-delà de sa participation, et disparaît avec les missions à la fin de la
conservation.

Les points :
- présence notée à une activité de terrain : 3 ;
- publication déclarée et relue : 3 ; déclarée, pas encore relue : 1 ;
- absence notée : −2 ; publication passée sans déclaration : −1 (jamais sous zéro).
"""

from dataclasses import dataclass
from datetime import date

# Du plus haut au plus bas : le premier seuil atteint donne le niveau.
NIVEAUX = (
    (15, "pilier", "Pilier"),
    (6, "actif", "Actif"),
    (1, "debutant", "Débutant"),
)
SANS_MISSION = ("nouveau", "Nouveau")
A_DEMARRER = ("a_demarrer", "À démarrer")
LIBELLES_NIVEAU = dict([SANS_MISSION, A_DEMARRER, *((cle, lib) for _, cle, lib in NIVEAUX)])
# En dessous, un bénévole avec au moins `DUES_MINIMUM` missions passées est à relancer.
FIABILITE_MINIMUM = 50
DUES_MINIMUM = 2


@dataclass
class Participation:
    """Ce qu'un bénévole a fait dans une campagne (missions annulées exclues)."""

    terrain: int = 0  # missions de terrain confiées
    terrain_passees: int = 0  # dont le jour est passé
    presences: int = 0
    absences: int = 0
    digitales: int = 0  # publications prises
    digitales_passees: int = 0
    preuves: int = 0  # relevés déclarés
    preuves_relues: int = 0
    preuves_rejetees: int = 0
    preuves_manquantes: int = 0  # publications d'un jour passé, sans relevé
    derniere: date | None = None  # dernier jour avec une présence ou une publication déclarée

    @property
    def points(self) -> int:
        en_attente = self.preuves - self.preuves_relues - self.preuves_rejetees
        brut = (
            3 * self.presences
            + 3 * self.preuves_relues
            + en_attente
            - 2 * self.absences
            - self.preuves_manquantes
        )
        return max(brut, 0)

    @property
    def dues(self) -> int:
        return self.terrain_passees + self.digitales_passees

    @property
    def fiabilite(self) -> int | None:
        """Part des missions passées tenues (présence ou preuve), en pour cent."""
        if not self.dues:
            return None
        tenues = self.presences + min(self.preuves, self.digitales_passees)
        return min(round(100 * tenues / self.dues), 100)

    @property
    def niveau(self) -> str:
        if not (self.terrain or self.digitales):
            return SANS_MISSION[0]
        for seuil, cle, _ in NIVEAUX:
            if self.points >= seuil:
                return cle
        return A_DEMARRER[0]

    def raisons_de_relancer(self) -> list[str]:
        raisons = []
        if self.preuves_manquantes:
            pluriel = "s" if self.preuves_manquantes > 1 else ""
            raisons.append(f"{self.preuves_manquantes} publication{pluriel} sans preuve")
        fiabilite = self.fiabilite
        if fiabilite is not None and self.dues >= DUES_MINIMUM and fiabilite < FIABILITE_MINIMUM:
            raisons.append(f"{fiabilite} % des missions tenues")
        if self.absences >= 2:
            raisons.append(f"{self.absences} absences")
        return raisons


# Ce que chaque mission rapporte, mission par mission : pour l'historique du bénévole. Les mêmes
# points que `Participation.points`, ligne à ligne (la somme peut descendre sous zéro ici ; le
# total, lui, ne descend jamais sous zéro).
RESULTATS = {
    "present": ("Présent", 3),
    "absent": ("Absent", -2),
    "relue": ("Preuve relue", 3),
    "a_relire": ("Preuve envoyée, à relire", 1),
    "refusee": ("Preuve refusée", 0),
    "sans_preuve": ("Sans preuve", -1),
    "a_venir": ("À venir", 0),
    "a_noter": ("Présence pas encore notée", 0),
}


def resultat(terrain: bool, passee: bool, presence: str | None, statut_releve: str | None) -> str:
    """Le résultat d'une mission (clé de `RESULTATS`), d'après ce que la coordination a noté."""
    if terrain:
        if presence == "present":
            return "present"
        if presence == "absent":
            return "absent"
        return "a_noter" if passee else "a_venir"
    if statut_releve == "relu":
        return "relue"
    if statut_releve == "rejete":
        return "refusee"
    if statut_releve is not None:
        return "a_relire"
    return "sans_preuve" if passee else "a_venir"


def prochain_niveau(points: int) -> tuple[str, int] | None:
    """Le niveau suivant et les points qui manquent pour l'atteindre ; aucun au sommet."""
    for seuil, _, libelle in reversed(NIVEAUX):
        if points < seuil:
            return libelle, seuil - points
    return None
