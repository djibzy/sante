"""Du centre en base à ce que l'API rend, et l'heure qu'il est pour lui."""

from collections.abc import Container
from datetime import date, datetime, timedelta
from typing import Any

from annuaire.models import Centre
from annuaire.schemas import CentreEquipe, CentreVue

COMMUNS = (
    "id", "nom", "type", "commune", "quartier", "repere", "telephone", "telephone_2",
    "toujours_ouvert", "horaires", "ferme_les_feries", "services", "latitude", "longitude",
    "verifie_le", "verifie_mode",
)  # fmt: skip


def ouvert(centre: Centre, instant: datetime, feries: Container[date] = ()) -> bool:
    """D'après ses horaires. Bamako est à l'heure UTC toute l'année ; une garde qui finit après
    minuit appartient au jour où elle commence."""
    if centre.toujours_ouvert:
        return True
    heure = f"{instant:%H:%M}"
    jour = instant.weekday()
    aujourdhui, hier = centre.horaires[jour], centre.horaires[jour - 1]
    if centre.ferme_les_feries:
        aujourdhui = None if instant.date() in feries else aujourdhui
        hier = None if instant.date() - timedelta(days=1) in feries else hier
    if aujourdhui:
        ouvre, ferme = aujourdhui["ouvre"], aujourdhui["ferme"]
        if ouvre <= heure and (heure < ferme or ferme < ouvre):
            debut, fin = aujourdhui.get("pause_debut"), aujourdhui.get("pause_fin")
            return not (debut and fin and debut <= heure < fin)
    return bool(hier and hier["ferme"] < hier["ouvre"] and heure < hier["ferme"])


def perimee(centre: Centre, instant: datetime, jours: int) -> bool:
    return centre.verifie_le is None or centre.verifie_le < instant - timedelta(days=jours)


def _champs(centre: Centre) -> dict[str, Any]:
    return {nom: getattr(centre, nom) for nom in COMMUNS}


def vue_publique(
    centre: Centre, instant: datetime, jours: int, feries: Container[date] = ()
) -> CentreVue:
    return CentreVue(
        **_champs(centre),
        ouvert_maintenant=ouvert(centre, instant, feries),
        a_confirmer=perimee(centre, instant, jours),
    )


def vue_equipe(centre: Centre, instant: datetime, jours: int) -> CentreEquipe:
    """Les signalements doivent être chargés."""
    return CentreEquipe(
        **_champs(centre),
        statut=centre.statut,
        motif_retrait=centre.motif_retrait,
        a_confirmer=perimee(centre, instant, jours),
        essais=centre.essais,
        dernier_essai_le=centre.dernier_essai_le,
        signalements=[s.motif for s in centre.signalements],
    )
