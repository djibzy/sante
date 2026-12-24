"""Les statistiques d'une chaîne : ce que ses missions ont produit sur une période, à la manière
d'un tableau de bord de chaîne vidéo.

Une chaîne, c'est YASAL (missions sans structure) ou un partenaire (missions de sa structure).
Les chiffres viennent des relevés des bénévoles : le « déclaré » (leur dernière déclaration
retenue) et le « confirmé » (ce que la direction a relu). Jamais un nom de bénévole, et tout
compte de 0 à 4 s'affiche « moins de 5 ».
"""

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from campagnes.comptages import PETIT, SEUIL, Cumul
from campagnes.models import Affectation, Campagne, OffreDigitale, PlanDigital, ReleveDigital
from campagnes.referentiel import (
    MESURES,
    StatutMission,
    StatutReleve,
    mesures_admises,
    nom_reseau,
)
from campagnes.vues import titre_sans_reseau

PERIODES = (7, 28, 90)
# Les tuiles du haut : ce qu'un partenaire regarde d'abord.
INTERACTIONS = ("reactions", "partages", "commentaires")
CLASSEMENT = 5


def effectif(nombre: int) -> dict[str, Any]:
    """Un nombre de bénévoles : exact à partir de 5, sinon « moins de 5 »."""
    if nombre < SEUIL:
        return {"valeur": None, "affichage": PETIT}
    return {"valeur": nombre, "affichage": str(nombre)}


def effectif_publications(nombre: int) -> dict[str, Any]:
    """Un nombre de publications : zéro s'écrit « 0 », car une publication n'est pas une
    personne ; de 1 à 4, « moins de 5 », pour ne pas désigner leurs auteurs."""
    return {"valeur": 0, "affichage": "0"} if nombre == 0 else effectif(nombre)


@dataclass
class _Tas:
    """Les relevés d'un regroupement (toute la chaîne, un réseau, une mission)."""

    publications: int = 0
    confirmees: int = 0
    benevoles: set[UUID] = field(default_factory=set)
    declare: dict[str, Cumul] = field(default_factory=lambda: defaultdict(Cumul))
    confirme: dict[str, Cumul] = field(default_factory=lambda: defaultdict(Cumul))

    def ajouter(
        self,
        admises: list[str],
        profil: UUID,
        declare: dict[str, Any],
        confirme: dict[str, Any] | None,
    ) -> None:
        """Un relevé ; seules les mesures que son réseau et son format permettent sont attendues."""
        self.publications += 1
        self.benevoles.add(profil)
        for mesure in admises:
            self.declare[mesure].ajouter(declare.get(mesure))
        if confirme is not None:
            self.confirmees += 1
            for mesure in admises:
                self.confirme[mesure].ajouter(confirme.get(mesure))

    def interactions(self) -> Cumul:
        """Réactions, partages et commentaires réunis : exact seulement si chaque part l'est."""
        parts = [self.declare[m] for m in INTERACTIONS]
        return Cumul(
            sum(c.somme for c in parts),
            sum(c.petits for c in parts),
            sum(c.connus for c in parts),
            sum(c.attendus for c in parts),
        )

    def vue(self) -> dict[str, Any]:
        mesures = [
            {
                "mesure": m,
                "libelle": libelle,
                "declare": self.declare[m].vue(),
                "confirme": self.confirme[m].vue() if self.confirmees else Cumul().vue(),
            }
            for m, libelle in MESURES.items()
            if self.declare[m].attendus
        ]
        return {
            "publications": effectif_publications(self.publications),
            "confirmees": effectif_publications(self.confirmees),
            "benevoles": effectif(len(self.benevoles)),
            "vues": self.declare["vues"].vue(),
            "interactions": self.interactions().vue(),
            "mesures": mesures,
        }


def _sources(releve: ReleveDigital) -> tuple[dict[str, Any], dict[str, Any] | None] | None:
    """Déclaré et confirmé d'un relevé, comme dans la synthèse : une déclaration non retenue
    compte pour sa dernière version relue, ou pas du tout."""
    confirme = releve.approuve["mesures"] if releve.approuve else None
    if releve.statut == StatutReleve.REJETE:
        return (confirme, confirme) if confirme is not None else None
    return releve.mesures, confirme


def bornes(jours: int, aujourd_hui: date) -> tuple[date, date]:
    return aujourd_hui - timedelta(days=jours - 1), aujourd_hui


async def chaine(
    session: AsyncSession,
    campagne: Campagne,
    structure_id: UUID | None,
    debut: date,
    fin: date,
) -> dict[str, Any]:
    """Les chiffres de la chaîne du `debut` au `fin` inclus, jour de publication en UTC."""
    filtre_chaine = (
        PlanDigital.structure_id.is_(None)
        if structure_id is None
        else PlanDigital.structure_id == structure_id
    )
    lignes = await session.execute(
        select(ReleveDigital, Affectation.profil_id, OffreDigitale, PlanDigital.id)
        .join(Affectation, Affectation.id == ReleveDigital.affectation_id)
        .join(OffreDigitale, OffreDigitale.id == Affectation.offre_id)
        .join(PlanDigital, PlanDigital.id == OffreDigitale.plan_id)
        .where(
            ReleveDigital.campagne_id == campagne.id,
            Affectation.statut != StatutMission.ANNULEE,
            filtre_chaine,
            ReleveDigital.publie_le >= datetime.combine(debut, time.min, UTC),
            ReleveDigital.publie_le < datetime.combine(fin + timedelta(days=1), time.min, UTC),
        )
    )
    total = _Tas()
    par_jour: dict[date, _Tas] = defaultdict(_Tas)
    par_reseau: dict[str, _Tas] = defaultdict(_Tas)
    par_mission: dict[UUID, _Tas] = defaultdict(_Tas)
    titres: dict[UUID, tuple[str, str]] = {}
    for releve, profil, offre, _plan in lignes:
        sources = _sources(releve)
        if sources is None:
            continue
        admises = mesures_admises(offre.reseau, offre.format)
        for tas in (
            total,
            par_jour[releve.publie_le.astimezone(UTC).date()],
            par_reseau[offre.reseau],
            par_mission[offre.id],
        ):
            tas.ajouter(admises, profil, *sources)
        titres[offre.id] = (titre_sans_reseau(offre.titre, offre.reseau), offre.reseau)

    serie = []
    jour = debut
    while jour <= fin:
        du_jour = par_jour.get(jour)
        vues = du_jour.declare["vues"] if du_jour else Cumul()
        serie.append(
            {
                "jour": jour.isoformat(),
                "vues": vues.somme,
                # Une part « moins de 5 » ou non mesurée : le chiffre du jour est un minimum.
                "minimum": vues.attendus > 0 and not vues.vue()["exact"],
                "interactions": du_jour.interactions().somme if du_jour else 0,
            }
        )
        jour += timedelta(days=1)

    meilleures = sorted(
        par_mission.items(),
        key=lambda paire: (paire[1].declare["vues"].somme, paire[1].publications),
        reverse=True,
    )[:CLASSEMENT]
    return {
        "debut": debut.isoformat(),
        "fin": fin.isoformat(),
        "totaux": total.vue(),
        "serie": serie,
        "reseaux": sorted(
            (
                {"reseau": reseau, "nom_reseau": nom_reseau(reseau), **tas.vue()}
                for reseau, tas in par_reseau.items()
            ),
            key=lambda r: (-r["vues"]["minimum_connu"], r["nom_reseau"]),
        ),
        "missions": [
            {
                "offre_id": offre_id,
                "titre": titres[offre_id][0],
                "reseau": titres[offre_id][1],
                "nom_reseau": nom_reseau(titres[offre_id][1]),
                **tas.vue(),
            }
            for offre_id, tas in meilleures
        ],
    }
