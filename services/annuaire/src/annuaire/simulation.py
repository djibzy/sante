"""Les exemples de la simulation (socle.simulation). La règle « aucune fiche inventée » tient pour
le vrai annuaire : ces centres-ci s'appellent « Exemple » et ne sortent pas de la simulation."""

from datetime import UTC, datetime, timedelta
from typing import Any

from annuaire.models import (
    Base,
    Centre,
    ModeVerification,
    Signalement,
    StatutCentre,
)
from annuaire.referentiel import COMMUNES
from socle.personnages import identifiant, personnage
from socle.simulation import Exemples, Graine, numero_fictif

JOUR = {"ouvre": "08:00", "ferme": "16:00"}
SEMAINE = [JOUR, JOUR, JOUR, JOUR, JOUR, None, None]
MODELES: tuple[tuple[str, str, list[str], bool], ...] = (
    ("CSCom Exemple", "cscom", ["consultation", "maternite", "vaccination"], False),
    ("Clinique Exemple", "clinique", ["consultation", "analyses", "enfants"], False),
    ("Hôpital Exemple", "hopital", ["urgences", "maternite", "depistage"], True),
)


async def remplir(graine: Graine) -> None:
    maintenant = datetime.now(UTC)
    verificateur = personnage("annuaire", "verificateur")
    assert verificateur is not None

    def centre(cle: str, commune: str, rang: int, **autres: Any) -> Centre:
        nom, type_, services, jour_et_nuit = MODELES[rang % len(MODELES)]
        numero = commune.rpartition("-")[2]
        valeurs: dict[str, Any] = {
            "nom": f"{nom} {numero}",
            "type": type_,
            "commune": commune,
            "quartier": "Quartier Exemple",
            "repere": "Repère inventé",
            "telephone": numero_fictif(rang),
            "horaires": SEMAINE,
            "toujours_ouvert": jour_et_nuit,
            "services": services,
            "statut": StatutCentre.EN_LIGNE,
            "verifie_le": maintenant - timedelta(days=rang),
            "verifie_mode": ModeVerification.TELEPHONE,
            "verifie_par": verificateur.id,
            **autres,
        }
        return Centre(id=identifiant("annuaire", cle), **valeurs)

    centres = [
        centre(f"{commune}-{n}", commune, 3 * c + n)
        for c, commune in enumerate(COMMUNES)
        for n in range(len(MODELES))
    ]
    centres[0].signalements = [Signalement(motif="telephone", signale_le=maintenant)]
    centres[1].verifie_le = maintenant - timedelta(days=120)  # à revoir
    brouillon: dict[str, Any] = {
        "statut": StatutCentre.BROUILLON,
        "verifie_le": None,
        "verifie_mode": None,
        "verifie_par": None,
    }
    centres += [
        centre("a-verifier-1", "commune-4", 20, nom="Cabinet Exemple à vérifier", **brouillon),
        centre("a-verifier-2", "commune-5", 21, nom="Pharmacie Exemple à vérifier",
               type="pharmacie", **brouillon),
    ]  # fmt: skip
    async with graine.session() as session:
        session.add_all(centres)


EXEMPLES = Exemples(
    outil="annuaire",
    metadata=Base.metadata,
    remplir=remplir,
    prealables=(
        "CREATE FUNCTION immutable_unaccent(text) RETURNS text LANGUAGE sql IMMUTABLE PARALLEL SAFE"
        " STRICT AS $$ SELECT public.unaccent('public.unaccent'::regdictionary, $1) $$",
    ),
)
