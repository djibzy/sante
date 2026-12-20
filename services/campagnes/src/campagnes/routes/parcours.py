"""Mon parcours : l'historique des missions du bénévole et sa progression, campagne par campagne.

Le niveau se calcule à chaque lecture (`campagnes.niveaux`), comme pour la coordination : rien
n'est ajouté à la fiche. Le bénévole ne voit que ses propres missions, dans les campagnes que nomme
son accès ; ni le rang des autres, ni leurs points.
"""

from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from campagnes import horloge, niveaux, vues
from campagnes.acces import Contexte
from campagnes.models import Activite, Affectation, OffreDigitale, ReleveDigital
from campagnes.referentiel import FERMEES, Genre, StatutMission
from campagnes.routes import BENEVOLE, campagnes_nommees, classement, fiche_benevole
from socle.db import session_db

routeur = APIRouter(prefix="/api/v1", tags=["espaces"])
# L'historique d'un téléphone reste court : les plus récentes d'abord.
HISTORIQUE = 100
REGLE = (
    "Présence notée : 3 points. Publication relue : 3, envoyée et pas encore relue : 1. "
    "Absence : −2. Publication passée sans preuve : −1. Le total ne descend jamais sous zéro."
)


@routeur.get("/espace-benevole/parcours", summary="L'historique de mes missions et ma progression")
async def mon_parcours(
    ctx: Contexte = Depends(BENEVOLE), session: AsyncSession = Depends(session_db)
) -> dict[str, Any]:
    profil = await fiche_benevole(session, ctx)
    campagnes = await campagnes_nommees(session, ctx)
    par_id = {c.id: c for c in campagnes}
    aujourdhui = horloge.aujourd_hui()

    progression = []
    for campagne in campagnes:
        part = (await classement.participations(session, campagne, profil_id=profil.id))[profil.id]
        prochain = niveaux.prochain_niveau(part.points)
        progression.append(
            {
                "reference": campagne.reference,
                "nom": campagne.nom,
                "identite": vues.identite(campagne),
                "ouverte": campagne.cycle not in FERMEES,
                "niveau": part.niveau,
                "libelle_niveau": niveaux.LIBELLES_NIVEAU[part.niveau],
                "points": part.points,
                "prochain_niveau": (
                    {"libelle": prochain[0], "points_manquants": prochain[1]} if prochain else None
                ),
                "missions_terrain": part.terrain,
                "presences": part.presences,
                "absences": part.absences,
                "publications": part.digitales,
                "preuves": part.preuves,
                "preuves_relues": part.preuves_relues,
                "preuves_manquantes": part.preuves_manquantes,
                "fiabilite": part.fiabilite,
                "derniere_activite": part.derniere,
            }
        )
    cumules = await classement.points_cumules(session, [profil.id])

    lignes = (
        await session.execute(
            select(
                Affectation.id,
                Affectation.campagne_id,
                Affectation.genre,
                Affectation.titre,
                Affectation.jour,
                Affectation.presence,
                Activite.nature,
                OffreDigitale.reseau,
                ReleveDigital.statut,
            )
            .outerjoin(Activite, Activite.id == Affectation.activite_id)
            .outerjoin(OffreDigitale, OffreDigitale.id == Affectation.offre_id)
            .outerjoin(ReleveDigital, ReleveDigital.affectation_id == Affectation.id)
            .where(
                Affectation.profil_id == profil.id,
                Affectation.campagne_id.in_(ctx.campagnes),
                Affectation.statut != StatutMission.ANNULEE,
            )
            .order_by(Affectation.jour.desc().nulls_first(), Affectation.id.desc())
            .limit(HISTORIQUE + 1)
        )
    ).all()
    historique = []
    for ident, campagne_id, genre, titre, jour, presence, nature, reseau, statut in lignes[
        :HISTORIQUE
    ]:
        terrain = genre == Genre.PHYSIQUE
        passee = jour is not None and jour < aujourdhui
        cle = niveaux.resultat(terrain, passee, presence, statut)
        libelle, points = niveaux.RESULTATS[cle]
        campagne = par_id[campagne_id]
        historique.append(
            vues.ligne_parcours(
                ident, campagne, titre, jour, terrain, nature, reseau, cle, libelle, points
            )
        )
    return {
        "campagnes": progression,
        "points_cumules": cumules.get(profil.id, 0),
        "niveaux": [
            {"cle": cle, "libelle": libelle, "seuil": seuil}
            for seuil, cle, libelle in reversed(niveaux.NIVEAUX)
        ],
        "historique": historique,
        "historique_tronque": len(lignes) > HISTORIQUE,
        "regle": REGLE,
    }
