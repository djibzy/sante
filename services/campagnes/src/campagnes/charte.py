"""La charte du bénévole, lue et acceptée avec la demande d'espace. Comme la notice, son texte
porte une version ; la demande garde la version et l'empreinte de ce qui a été lu.

Ce sont des engagements de conduite, pas des données sur la personne : rien ne s'ajoute à sa
fiche. Projet à faire valider par la direction de la campagne (`CAMPAGNES_CHARTE_VALIDEE`).
"""

import hashlib
import json
from typing import Any

from campagnes.config import ParametresCampagnes

VERSION = "2026-12-01.1"
TITRE = "Charte du bénévole"
ENGAGEMENTS = (
    "Je respecte chaque personne rencontrée. Je ne juge pas, je ne me moque pas, et je ne fais "
    "aucune différence selon l'âge, le sexe, l'origine, la religion ou l'état de santé.",
    "Je garde pour moi ce que j'apprends sur les personnes. Je ne demande à personne son statut, "
    "ses résultats ou ses traitements, et je n'en note jamais.",
    "Je ne donne ni diagnostic ni conseil médical : j'oriente vers les professionnels et les "
    "lieux indiqués par la campagne.",
    "Je diffuse les messages validés par la campagne, sans les modifier.",
    "Je ne photographie ni ne filme personne sans son accord, et jamais un mineur sans l'accord "
    "de ses parents.",
    "Je n'accepte ni argent ni cadeau des personnes sensibilisées, et je n'abuse jamais de ma "
    "place de bénévole.",
    "Je signale à mon référent, ou par « Signaler un problème », tout incident ou comportement "
    "qui met quelqu'un en danger.",
    "Je préviens mon référent dès que je ne peux pas tenir une mission.",
)


def charte(parametres: ParametresCampagnes) -> dict[str, Any]:
    contenu: dict[str, Any] = {
        "version": VERSION,
        "titre": TITRE,
        "engagements": list(ENGAGEMENTS),
        "texte_accord": "J'ai lu cette charte, ou elle m'a été expliquée, et je m'y engage.",
        "texte_majorite": "J'ai 18 ans ou plus.",
    }
    empreinte = hashlib.sha256(
        json.dumps(contenu, ensure_ascii=False, sort_keys=True).encode()
    ).hexdigest()
    return {**contenu, "a_valider": not parametres.charte_validee, "empreinte": empreinte}
