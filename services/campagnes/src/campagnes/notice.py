"""La notice lue avant toute demande d'accès. Son texte porte une version ; l'accord garde la
version et l'empreinte de ce qui a été lu. Tout changement de texte change la version.

Projet à faire valider par un juriste (responsable de traitement, formalités, hébergement) avant
toute collecte réelle : tant que le responsable et le contact ne sont pas réglés, la notice le dit.
"""

import hashlib
import json
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from campagnes.config import ParametresCampagnes
from campagnes.models import Reglage

VERSION = "2026-12-16.1"
TITRE = "Avant de demander votre espace"
# Réglage de l'instance : le responsable et le contact saisis par le propriétaire dans « Accès ».
# Ils l'emportent sur CAMPAGNES_RESPONSABLE_TRAITEMENT et CAMPAGNES_CONTACT_DONNEES (infra/.env).
COORDONNEES = "notice"


async def coordonnees(session: AsyncSession, parametres: ParametresCampagnes) -> dict[str, str]:
    """Le responsable du traitement et le contact cités par la notice : ceux du propriétaire
    s'il les a saisis, sinon ceux des réglages du serveur."""
    reglage = await session.get(Reglage, COORDONNEES)
    valeur = reglage.valeur if reglage else {}
    return {
        "responsable": valeur.get("responsable") or parametres.responsable_traitement,
        "contact": valeur.get("contact") or parametres.contact_donnees,
    }


def notice(parametres: ParametresCampagnes, coordonnees_: dict[str, str]) -> dict[str, Any]:
    nom = parametres.nom_service
    responsable, contact_donnees = coordonnees_["responsable"], coordonnees_["contact"]
    a_valider = not (responsable and contact_donnees)
    contact = contact_donnees or "le propriétaire ou la direction de la campagne"
    paragraphes = [
        f"{nom} utilise votre nom, le numéro de téléphone de votre compte YASAL, le type de "
        "participation demandé, la campagne choisie et, si vous les indiquez, votre quartier ou "
        "votre zone et vos disponibilités, pour examiner votre demande et organiser les campagnes "
        "qui vous seront confiées.",
        "Le propriétaire et la direction examinent cette demande ; ils peuvent vous rappeler au "
        "numéro de votre compte pour vérifier qu'elle vient bien de vous. Une acceptation donne "
        "seulement le rôle et les campagnes décidés. Aucun soin ni aucun service ne dépend de "
        "votre inscription.",
        "Pendant la campagne, l'outil garde aussi vos missions, vos présences et vos heures "
        "déclarées par la coordination, les compteurs que vous déclarez pour vos publications "
        "avec, si vous les ajoutez, un court compte rendu et une capture d'écran de votre "
        "publication (lue par vous, le propriétaire et la direction), vos messages dans "
        "« Messages » et, si vous en envoyez, vos signalements (un texte court, lu par la "
        "direction). Votre avis de fin de campagne est compté sans votre nom : l'outil note "
        "seulement que vous avez répondu. Si l'équipe active les rappels par SMS, un rappel "
        "court peut être envoyé au numéro de votre compte.",
        "N'écrivez jamais de statut VIH, de résultat de test ou de dépistage, de diagnostic, de "
        "traitement, d'orientation sexuelle, d'appartenance à une population clé, ni "
        "d'information sur une personne sensibilisée. Cette règle vaut aussi pour vous-même, "
        "pour vos messages et pour les captures d'écran que vous joignez. Les personnes "
        "touchées par une campagne ne sont suivies que par des nombres anonymes.",
        f"Une demande refusée ou restée sans suite n'est plus gardée après "
        f"{parametres.demandes_conservation_jours} jours. Les coordonnées et les missions d'une "
        f"campagne ne sont plus modifiables {parametres.conservation_jours} jours après sa fin, "
        "puis sont effacées. Des copies de sauvegarde chiffrées peuvent les garder jusqu'à "
        f"{parametres.sauvegardes_jours} jours de plus, avant d'être écrasées.",
        "Vous pouvez supprimer vous-même votre compte et vos données de coordination, depuis "
        "« Mon compte ». Vous pouvez aussi les consulter, les faire corriger ou retirer votre "
        f"demande auprès de : {contact}.",
    ]
    if responsable:
        paragraphes.append(f"Responsable de ces données : {responsable}.")
    if a_valider:
        paragraphes.append(
            "Projet de notice : le responsable du traitement, les formalités et l'hébergement "
            "restent à faire valider avant toute collecte réelle. Cette version sert aux essais."
        )
    contenu: dict[str, Any] = {
        "version": VERSION,
        "titre": TITRE,
        "paragraphes": paragraphes,
        "responsable": responsable,
        "contact": contact_donnees,
        "texte_accord": (
            "J'ai lu cette information, ou elle m'a été expliquée. Je demande cet espace et "
            f"j'accepte que {nom} utilise mes seules données de coordination décrites ci-dessus."
        ),
        "audio": (
            "Version audio en bambara à faire enregistrer par une personne compétente ; aucune "
            "traduction automatique."
        ),
    }
    empreinte = hashlib.sha256(
        json.dumps(contenu, ensure_ascii=False, sort_keys=True).encode()
    ).hexdigest()
    return {**contenu, "a_valider": a_valider, "empreinte": empreinte}
