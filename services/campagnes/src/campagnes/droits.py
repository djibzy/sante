"""Les espaces de travail d'un membre de la direction, et ce que chacun ouvre dans l'API.

Un trésorier est un membre de la direction limité à l'espace « budget » : il ne lit ni ne change le
reste. Une seule table le dit, route par route. Une route absente de la table est refusée à un
membre limité ; un test vérifie qu'aucune n'est oubliée. Sans espace choisi, un membre de la
direction les a tous ; les autres rôles gardent leurs règles, écrites sur chaque route.
"""

from campagnes.referentiel import Espace

_C, _P, _B, _A, _R = (
    Espace.CADRAGE, Espace.PUBLICATIONS, Espace.BENEVOLES, Espace.BUDGET, Espace.RESULTATS,
)  # fmt: skip

# Ouvert à tout membre : son compte, sa messagerie, ses propres missions de bénévole, ce que
# l'outil montre à tous (kit, bibliothèque) et la fiche des campagnes de son périmètre.
PREFIXES_COMMUNS = (
    "/api/v1/moi",
    "/api/v1/demande",
    "/api/v1/messagerie",
    "/api/v1/espace-benevole",
)
COMMUNES = {
    "GET /referentiel",
    "GET /campagnes",
    "GET /campagnes/{reference}",
    "GET /campagnes/{reference}/logo",
    "GET /campagnes/{reference}/kit",
    "GET /campagnes/{reference}/kit/{code}.png",
    "GET /campagnes/{reference}/kit.zip",
    "GET /bibliotheque",
    "GET /accords/miennes",
    "GET /fichiers/{fichier_id}",
    # Le point du jour ne rend à chacun que les lignes de ses espaces (`visible`).
    "GET /campagnes/{reference}/pilotage",
}
# À une direction qui a tous les espaces (chaque route garde ses propres conditions), jamais à un
# membre limité : ouvrir ou supprimer une campagne, donner des accès, lire le journal.
RESERVEES = {
    "POST /campagnes",
    "POST /campagnes/{reference}/copie",
    "DELETE /campagnes/{reference}",
    "POST /campagnes/{reference}/suppression-definitive",
    "PUT /reference/journees/{cle}/retenue",
    "PUT /structures/{structure_id}/regle-de-publication",
    "POST /plans-digitaux/{plan_id}/accord",
    "POST /contenus/{contenu_id}/remise",
    "GET /journal",
    "GET /accords",
    "GET /accords/equipe",
    "POST /accords/{plan_id}/decision",
    "GET /admin/demandes",
    "POST /admin/demandes/{demande_id}/decision",
    "POST /admin/demandes/decisions",
    "GET /admin/membres",
    "PATCH /admin/membres/{membre_id}",
    "POST /admin/membres/{membre_id}/retrait",
    "PUT /admin/editeur-annuaire",
    "GET /admin/notice",
    "PUT /admin/notice",
    "GET /espace-partenaire",
    "POST /espace-partenaire/partenariats/{partenariat_id}/reponse",
    "GET /espace-partenaire/catalogue",
    "GET /espace-partenaire/propositions",
    "POST /espace-partenaire/participations",
    "POST /espace-partenaire/campagnes",
    "POST /espace-partenaire/propositions/{proposition_id}/retrait",
    "GET /admin/affiches",
    "POST /admin/affiches",
    "PATCH /admin/affiches/{affiche_id}",
    "PUT /admin/affiches/{affiche_id}/image",
    "DELETE /admin/affiches/{affiche_id}",
    "GET /admin/propositions",
    "POST /admin/propositions/{proposition_id}/reponse",
}
PAR_ESPACE: dict[str, tuple[Espace, ...]] = {
    "GET /campagnes/{reference}/evenements": (_P, _B),
    "POST /campagnes/{reference}/evenements": (_P, _B),
    "PATCH /evenements/{evenement_id}": (_P, _B),
    "DELETE /evenements/{evenement_id}": (_P, _B),
    "GET /evenements/{evenement_id}/inscrits": (_P, _B),
    "GET /campagnes/{reference}/rapport-public": (_R,),
    "PUT /campagnes/{reference}/rapport-public": (_R,),
    "PUT /campagnes/{reference}/validations": (_C,),
    "POST /campagnes/{reference}/cycle": (_C,),
    "PUT /campagnes/{reference}/identite": (_C,),
    "GET /campagnes/{reference}/logos-attestation": (_C,),
    "PUT /campagnes/{reference}/logos-attestation": (_C,),
    "PUT /campagnes/{reference}/regle-attestation": (_C,),
    "GET /campagnes/{reference}/attestation-exemple": (_C,),
    "GET /campagnes/{reference}/actions": (_C,),
    "POST /campagnes/{reference}/actions": (_C,),
    "POST /campagnes/{reference}/actions/plan-type": (_C,),
    "PATCH /actions/{action_id}": (_C,),
    "DELETE /actions/{action_id}": (_C,),
    "GET /campagnes/{reference}/risques": (_C,),
    "POST /campagnes/{reference}/risques": (_C,),
    "PATCH /risques/{risque_id}": (_C,),
    "DELETE /risques/{risque_id}": (_C,),
    "PATCH /campagnes/{reference}": (_C,),
    "PUT /campagnes/{reference}/recrutement": (_C, _B),
    "GET /reference/journees": (_C, _P),
    "GET /campagnes/{reference}/contenus": (_C, _P),
    "POST /campagnes/{reference}/contenus": (_C, _P),
    "PATCH /contenus/{contenu_id}": (_C, _P),
    "DELETE /contenus/{contenu_id}": (_C, _P),
    "POST /contenus/{contenu_id}/validation": (_C, _P),
    "POST /contenus/{contenu_id}/retrait": (_C, _P),
    "GET /campagnes/{reference}/fichiers": (_C, _P),
    "POST /campagnes/{reference}/fichiers": (_C, _P),
    "POST /campagnes/{reference}/fichiers/analyse": (_C, _P),
    "POST /campagnes/{reference}/fichiers/legendes": (_C, _P),
    "GET /campagnes/{reference}/fichiers/rattrapage": (_C, _P),
    "POST /campagnes/{reference}/fichiers/reglages": (_C, _P),
    "PATCH /fichiers/{fichier_id}": (_C, _P),
    "DELETE /fichiers/{fichier_id}": (_C, _P),
    "PUT /fichiers/{fichier_id}/miniature": (_C, _P),
    "GET /campagnes/{reference}/apercu/benevole": (_C, _P, _B),
    "GET /campagnes/{reference}/apercu/partenaire": (_C, _A),
    "GET /structures": (_C, _A),
    "POST /structures": (_C, _A),
    "PATCH /structures/{structure_id}": (_C, _A),
    "DELETE /structures/{structure_id}": (_C, _A),
    "GET /campagnes/{reference}/digital": (_P,),
    "PUT /campagnes/{reference}/digital/objectifs": (_P,),
    "POST /campagnes/{reference}/digital/plans": (_P,),
    "GET /campagnes/{reference}/digital/releves": (_P,),
    "PUT /plans-digitaux/{plan_id}": (_P,),
    "DELETE /plans-digitaux/{plan_id}": (_P,),
    "POST /campagnes/{reference}/missions": (_P,),
    "POST /releves-digitaux/{releve_id}/revue": (_P,),
    "GET /releves-digitaux/{releve_id}/capture": (_P,),
    "GET /campagnes/{reference}/tableau-du-jour": (_P, _B),
    "GET /campagnes/{reference}/publications-du-jour": (_P, _B),
    "GET /annonces": (_P, _B),
    "POST /campagnes/{reference}/annonces": (_P, _B),
    "GET /campagnes/{reference}/statistiques": (_P, _R),
    "GET /campagnes/{reference}/activites": (_B,),
    "POST /campagnes/{reference}/activites": (_B,),
    "PATCH /activites/{activite_id}": (_B,),
    "DELETE /activites/{activite_id}": (_B,),
    "GET /activites/{activite_id}/feuille.pdf": (_B,),
    "POST /activites/{activite_id}/presences": (_B,),
    "GET /campagnes/{reference}/affectations": (_B,),
    "POST /campagnes/{reference}/affectations": (_B,),
    "POST /campagnes/{reference}/affectations/equipe": (_B,),
    "PATCH /affectations/{mission_id}": (_B,),
    "POST /affectations/{mission_id}/annulation": (_B,),
    "GET /campagnes/{reference}/attestations": (_B,),
    "GET /campagnes/{reference}/attestations/{profil_id}": (_B,),
    "GET /campagnes/{reference}/classement": (_B,),
    "GET /campagnes/{reference}/prioritaires": (_B,),
    "GET /campagnes/{reference}/signalements": (_B,),
    "PATCH /signalements/{signalement_id}": (_B,),
    "GET /profils": (_B,),
    "POST /profils": (_B,),
    "POST /profils/import": (_B,),
    "GET /profils/{profil_id}": (_B,),
    "PATCH /profils/{profil_id}": (_B,),
    "DELETE /profils/{profil_id}": (_B,),
    "GET /admin/editeur-annuaire": (_B,),
    "POST /campagnes/{reference}/budget": (_A,),
    "PATCH /budget/{ligne_id}": (_A,),
    "DELETE /budget/{ligne_id}": (_A,),
    "POST /campagnes/{reference}/partenariats": (_A,),
    "PATCH /partenariats/{partenariat_id}": (_A,),
    "DELETE /partenariats/{partenariat_id}": (_A,),
    "GET /campagnes/{reference}/moyens": (_A, _R),
    "GET /campagnes/{reference}/indicateurs": (_R,),
    "POST /campagnes/{reference}/indicateurs": (_R,),
    "POST /campagnes/{reference}/indicateurs/jeu-type": (_R,),
    "PATCH /indicateurs/{indicateur_id}": (_R,),
    "DELETE /indicateurs/{indicateur_id}": (_R,),
    "PUT /indicateurs/{indicateur_id}/valeurs": (_R,),
    "GET /campagnes/{reference}/bilan": (_R,),
    "GET /campagnes/{reference}/bilan.csv": (_R,),
    "GET /campagnes/{reference}/rapport.pdf": (_R,),
    "GET /campagnes/{reference}/export.zip": (_R,),
    "PUT /campagnes/{reference}/evaluation": (_R,),
}

# Les lignes du point du jour, et les espaces qui les traitent.
LIGNES_DU_JOUR = {
    "actions": (_C,),
    "risques": (_C,),
    "contenus": (_C, _P),
    "releves": (_P,),
    "activites": (_B,),
    "signalements": (_B,),
    "demandes": (_B,),
    "moyens": (_A,),
}


def commune(methode: str, chemin: str) -> bool:
    return (
        any(chemin == p or chemin.startswith(f"{p}/") for p in PREFIXES_COMMUNS)
        or f"{methode} {chemin.removeprefix('/api/v1')}" in COMMUNES
    )


def permise(espaces: frozenset[Espace], methode: str, chemin: str) -> bool:
    """Un membre limité à ces espaces peut-il appeler cette route (chemin tel que déclaré) ?"""
    if commune(methode, chemin):
        return True
    admis = PAR_ESPACE.get(f"{methode} {chemin.removeprefix('/api/v1')}", ())
    return not espaces.isdisjoint(admis)
