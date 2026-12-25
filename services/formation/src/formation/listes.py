"""Comparer les demandes d'inscription à la liste donnée par l'école. L'équipe garde le dernier
mot : un nom proche n'est qu'une proposition."""

import re
import unicodedata
from difflib import SequenceMatcher

from formation.models import Inscription
from formation.schemas import Rapprochement, ResultatRapprochement

PROCHE = 0.8


def _cle(nom: str) -> str:
    """« KEÏTA  Moussa » et « Moussa Keita » : la même clé."""
    sans_accent = unicodedata.normalize("NFKD", nom).encode("ascii", "ignore").decode().lower()
    return " ".join(sorted(re.findall(r"[a-z]+", sans_accent)))


def rapprocher(demandes: list[Inscription], noms: list[str]) -> ResultatRapprochement:
    # Une ligne copiée d'un tableau peut porter un numéro d'ordre : seules les lettres comptent.
    restants = [(nom, cle) for nom in noms if (cle := _cle(nom))]
    trouves: dict[int, tuple[str, str]] = {}
    for rang, demande in enumerate(demandes):  # d'abord les noms identiques
        exact = next((r for r in restants if r[1] == _cle(demande.nom)), None)
        if exact is not None:
            trouves[rang] = (exact[0], "exact")
            restants.remove(exact)
    paires = sorted(
        (
            (SequenceMatcher(None, _cle(demande.nom), ligne[1]).ratio(), rang, ligne)
            for rang, demande in enumerate(demandes)
            if rang not in trouves
            for ligne in restants
        ),
        key=lambda paire: -paire[0],
    )
    for ressemblance, rang, ligne in paires:
        if ressemblance < PROCHE:
            break
        if rang not in trouves and ligne in restants:
            trouves[rang] = (ligne[0], "proche")
            restants.remove(ligne)
    return ResultatRapprochement(
        demandes=[
            Rapprochement.model_validate(
                {
                    "inscription_id": d.id,
                    "nom": d.nom,
                    "pseudonyme": d.pseudonyme,
                    "trouve": trouves.get(rang, ("", ""))[0],
                    "accord": trouves.get(rang, ("", "absent"))[1],
                }
            )
            for rang, d in enumerate(demandes)
        ],
        sans_demande=[nom for nom, _ in restants],
    )
