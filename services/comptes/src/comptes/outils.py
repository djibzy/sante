"""Outils en ligne de commande du service Comptes.

uv run python -m comptes.outils generer-cles
uv run python -m comptes.outils creer-admin --telephone "76 12 34 56" --nom "Prénom Nom"
uv run python -m comptes.outils attribuer-role --telephone "76 12 34 56" --role boutique:admin
uv run python -m comptes.outils retirer-role --telephone "76 12 34 56" --role boutique:pro
uv run python -m comptes.outils autoriser-publication --telephone "76123456" --genre annuaire:fiche
uv run python -m comptes.outils code-de-secours --telephone "76 12 34 56"
uv run python -m comptes.outils retirer-second-facteur --telephone "76 12 34 56"
uv run python -m comptes.outils entretien   (durées de conservation, chaque nuit)
"""

import argparse
import asyncio
import getpass
import sys
from datetime import UTC, datetime

from argon2 import PasswordHasher
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from sqlalchemy import select, update

from comptes import codes
from comptes.cles import pem_prive, pem_public
from comptes.config import ROLE_AIDE, ParametresComptes
from comptes.entretien import entretenir
from comptes.models import JetonRafraichissement, JournalAudit, Utilisateur
from socle.audit import journaliser
from socle.db import creer_moteur, fabrique_sessions
from socle.publication import GENRES
from socle.security import ROLE_ADMIN
from socle.telephones import normaliser_telephone


def generer_cles() -> None:
    """Affiche une paire de clés au format des fichiers .env (clé privée : à garder secrète)."""
    cle = Ed25519PrivateKey.generate()
    print(f'COMPTES_JWT_CLE_PRIVEE="{pem_prive(cle)}"')
    publique = pem_public(cle.public_key())
    for prefixe in ("COMPTES", "BOUTIQUE"):
        print(f'{prefixe}_JWT_CLE_PUBLIQUE="{publique}"')


async def creer_admin(telephone_brut: str, nom: str) -> None:
    p = ParametresComptes()
    telephone = normaliser_telephone(telephone_brut, p.region_telephone)
    mot_de_passe = getpass.getpass("Mot de passe (8 caractères minimum) : ")
    if len(mot_de_passe) < 8 or mot_de_passe != getpass.getpass("Confirmation : "):
        sys.exit("Mot de passe trop court ou différent de la confirmation.")
    moteur = creer_moteur(p.database_url, pool=False)
    async with fabrique_sessions(moteur)() as session:
        requete = select(Utilisateur).where(Utilisateur.telephone == telephone)
        utilisateur = (await session.execute(requete)).scalar_one_or_none()
        if utilisateur is None:
            utilisateur = Utilisateur(
                telephone=telephone,
                nom=nom,
                mot_de_passe_hash=PasswordHasher().hash(mot_de_passe),
                roles=[ROLE_ADMIN],
            )
            session.add(utilisateur)
        elif ROLE_ADMIN not in utilisateur.roles:
            utilisateur.roles = [*utilisateur.roles, ROLE_ADMIN]
        await session.commit()
    await moteur.dispose()
    print(f"Administrateur prêt : {telephone}")


# Rôles attribuables en ligne de commande ; un rôle mal orthographié serait sans effet.
ROLES_CONNUS = frozenset(
    {
        ROLE_ADMIN,
        ROLE_AIDE,
        "boutique:admin",
        "boutique:atelier",
        "boutique:partenaire",
        "boutique:pro",
        "prestations:admin",
        "prestations:terrain",
        "formation:admin",
        "formation:relecteur",
        "professionnels:admin",
        "professionnels:moderateur",
        "marche:admin",
        "annuaire:admin",
        "annuaire:verificateur",
        # Le propriétaire de Campagnes ; les autres rôles se donnent dans Campagnes même.
        "campagnes:proprietaire",
    }
)


async def changer_role(
    telephone_brut: str, role: str, *, retirer: bool = False, database_url: str | None = None
) -> list[str]:
    """Donne ou retire un rôle à un compte existant ; renvoie ses rôles après modification."""
    if role not in ROLES_CONNUS:
        raise ValueError(f"Rôle inconnu : {role} (connus : {', '.join(sorted(ROLES_CONNUS))})")
    p = ParametresComptes()
    telephone = normaliser_telephone(telephone_brut, p.region_telephone)
    moteur = creer_moteur(database_url or p.database_url, pool=False)
    try:
        async with fabrique_sessions(moteur)() as session:
            requete = select(Utilisateur).where(Utilisateur.telephone == telephone)
            utilisateur = (await session.execute(requete)).scalar_one_or_none()
            if utilisateur is None:
                raise LookupError(f"Aucun compte pour {telephone}")
            roles = [r for r in utilisateur.roles if r != role]
            utilisateur.roles = roles if retirer else [*roles, role]
            journaliser(
                session,
                JournalAudit,
                action="utilisateur.role_retire" if retirer else "utilisateur.role_attribue",
                objet_type="utilisateur",
                objet_id=utilisateur.id,
                details={"role": role, "par": "ligne de commande"},
            )
            await session.commit()
            return list(utilisateur.roles)
    finally:
        await moteur.dispose()


async def autoriser_publication(
    telephone_brut: str, genres: list[str], *, database_url: str | None = None
) -> list[str]:
    """Ce que cette personne met en ligne sans l'accord de la direction. Remplace la liste."""
    if inconnus := set(genres) - set(GENRES):
        raise ValueError(f"Inconnu : {', '.join(sorted(inconnus))} (connus : {', '.join(GENRES)})")
    p = ParametresComptes()
    telephone = normaliser_telephone(telephone_brut, p.region_telephone)
    moteur = creer_moteur(database_url or p.database_url, pool=False)
    try:
        async with fabrique_sessions(moteur)() as session:
            utilisateur = await session.scalar(
                select(Utilisateur).where(Utilisateur.telephone == telephone).with_for_update()
            )
            if utilisateur is None:
                raise LookupError(f"Aucun compte pour {telephone}")
            avant, utilisateur.publications = utilisateur.publications, sorted(set(genres))
            journaliser(
                session,
                JournalAudit,
                action="gestion.publications",
                objet_type="utilisateur",
                objet_id=utilisateur.id,
                details={
                    "avant": avant,
                    "apres": utilisateur.publications,
                    "par": "ligne de commande",
                },
            )
            await session.commit()
            return list(utilisateur.publications)
    finally:
        await moteur.dispose()


SECOURS_MINUTES = 30


async def code_de_secours(telephone_brut: str, *, database_url: str | None = None) -> str:
    """Un code pour choisir un nouveau mot de passe, sans SMS : l'exploitant le lit à la
    personne, qui le saisit sur « Mot de passe oublié » → « J'ai déjà un code ».

    À n'utiliser qu'après avoir vérifié qui demande (rappel au numéro du compte, personne
    connue de l'équipe) : ce code ouvre le compte. Chaque code est journalisé."""
    p = ParametresComptes()
    telephone = normaliser_telephone(telephone_brut, p.region_telephone)
    moteur = creer_moteur(database_url or p.database_url, pool=False)
    try:
        async with fabrique_sessions(moteur)() as session:
            utilisateur = await session.scalar(
                select(Utilisateur).where(Utilisateur.telephone == telephone).with_for_update()
            )
            if utilisateur is None or not utilisateur.est_actif:
                raise LookupError(f"Aucun compte actif pour {telephone}")
            code = await codes.creer(
                session,
                utilisateur,
                "mot_de_passe",
                p,
                validite_minutes=SECOURS_MINUTES,
                sans_limite=True,
            )
            assert code is not None
            journaliser(
                session,
                JournalAudit,
                action="mot_de_passe.code_de_secours",
                objet_type="utilisateur",
                objet_id=utilisateur.id,
                details={"par": "ligne de commande"},
            )
            await session.commit()
            return code
    finally:
        await moteur.dispose()


async def retirer_second_facteur(telephone_brut: str, *, database_url: str | None = None) -> bool:
    """Téléphone perdu ou application effacée : retire le second code du compte et ferme ses
    sessions. La personne se reconnecte avec son mot de passe, puis réactive un second code.

    À n'utiliser qu'après avoir vérifié qui demande : le second code protège justement contre
    quelqu'un qui connaîtrait le mot de passe. Renvoie faux si le compte n'en avait pas."""
    p = ParametresComptes()
    telephone = normaliser_telephone(telephone_brut, p.region_telephone)
    moteur = creer_moteur(database_url or p.database_url, pool=False)
    try:
        async with fabrique_sessions(moteur)() as session:
            utilisateur = await session.scalar(
                select(Utilisateur).where(Utilisateur.telephone == telephone).with_for_update()
            )
            if utilisateur is None or not utilisateur.est_actif:
                raise LookupError(f"Aucun compte actif pour {telephone}")
            if not utilisateur.second_facteur_secret:
                return False
            utilisateur.second_facteur_secret = None
            utilisateur.second_facteur_actif_le = None
            utilisateur.second_facteur_pas = None
            await session.execute(
                update(JetonRafraichissement)
                .where(
                    JetonRafraichissement.utilisateur_id == utilisateur.id,
                    JetonRafraichissement.revoque_le.is_(None),
                )
                .values(revoque_le=datetime.now(UTC))
            )
            journaliser(
                session,
                JournalAudit,
                action="second_facteur.retire",
                objet_type="utilisateur",
                objet_id=utilisateur.id,
                details={"par": "ligne de commande"},
            )
            await session.commit()
            return True
    finally:
        await moteur.dispose()


async def entretien(database_url: str | None = None) -> str:
    moteur = creer_moteur(database_url or ParametresComptes().database_url, pool=False)
    try:
        bilan = await entretenir(fabrique_sessions(moteur))
    finally:
        await moteur.dispose()
    return (
        f"Effacés : {bilan.codes} code(s), {bilan.sessions} session(s) ; "
        f"adresses IP retirées du journal : {bilan.adresses_ip}"
    )


def main(argv: list[str] | None = None) -> None:
    analyseur = argparse.ArgumentParser(prog="comptes.outils")
    commandes = analyseur.add_subparsers(dest="commande", required=True)
    commandes.add_parser("generer-cles", help="Générer une paire de clés de signature")
    commandes.add_parser("entretien", help="Appliquer les durées de conservation des données")
    admin = commandes.add_parser("creer-admin", help="Créer ou promouvoir un administrateur")
    admin.add_argument("--telephone", required=True)
    admin.add_argument("--nom", required=True)
    for nom, aide in (
        ("attribuer-role", "Donner un rôle (boutique:admin, boutique:pro…)"),
        ("retirer-role", "Retirer un rôle"),
    ):
        sous = commandes.add_parser(nom, help=aide)
        sous.add_argument("--telephone", required=True)
        sous.add_argument("--role", required=True, choices=sorted(ROLES_CONNUS))
    publier = commandes.add_parser(
        "autoriser-publication",
        help="Ce qu'une personne met en ligne sans l'accord de la direction",
    )
    publier.add_argument("--telephone", required=True)
    publier.add_argument("--genre", action="append", default=[], choices=sorted(GENRES))
    secours = commandes.add_parser(
        "code-de-secours", help="Code pour un mot de passe oublié, à lire à la personne (sans SMS)"
    )
    secours.add_argument("--telephone", required=True)
    sans_second = commandes.add_parser(
        "retirer-second-facteur",
        help="Retirer le second code d'un compte (téléphone perdu), après vérification",
    )
    sans_second.add_argument("--telephone", required=True)
    arguments = analyseur.parse_args(argv)
    if arguments.commande == "generer-cles":
        generer_cles()
    elif arguments.commande == "entretien":
        print(asyncio.run(entretien()))
    elif arguments.commande == "creer-admin":
        asyncio.run(creer_admin(arguments.telephone, arguments.nom))
    elif arguments.commande == "code-de-secours":
        code = asyncio.run(code_de_secours(arguments.telephone))
        print(
            f"Code de secours pour {arguments.telephone} : {code}\n"
            f"Valable {SECOURS_MINUTES} minutes, une seule fois. À lire à la personne après "
            "avoir vérifié qui elle est ; elle le saisit sur « Mot de passe oublié », "
            "« J'ai déjà un code ».\n"
            "Compte protégé par un second code : il lui sera demandé aussi. Si elle n'a plus son "
            "téléphone, lancez d'abord « retirer-second-facteur »."
        )
    elif arguments.commande == "autoriser-publication":
        genres = asyncio.run(autoriser_publication(arguments.telephone, arguments.genre))
        print(f"{arguments.telephone} publie sans accord : {', '.join(genres) or 'rien'}")
    elif arguments.commande == "retirer-second-facteur":
        retire = asyncio.run(retirer_second_facteur(arguments.telephone))
        print(
            f"Second code retiré pour {arguments.telephone} : ses sessions sont fermées, la "
            "personne se reconnecte avec son mot de passe."
            if retire
            else f"Aucun second code sur le compte {arguments.telephone} : rien n'a changé."
        )
    else:
        retirer = arguments.commande == "retirer-role"
        roles = asyncio.run(changer_role(arguments.telephone, arguments.role, retirer=retirer))
        print(f"Rôles de {arguments.telephone} : {', '.join(roles) or 'aucun'}")


if __name__ == "__main__":
    main()
