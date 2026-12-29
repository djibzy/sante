"""Bot Telegram de Yasal Santé : codes de connexion, puis rappels et annonces des produits.

Une personne relie son compte depuis « Mon compte » : le site lui donne un lien
`https://t.me/<bot>?start=<compte>_<code>` ; Telegram ouvre la conversation avec le bot et lui
envoie `/start <compte>_<code>` ; le bot vérifie le code (comptes.codes, objet « telegram ») et
garde le numéro de la conversation (models.LiaisonTelegram). On peut aussi créer son compte par le
bot, qui y relie aussitôt la conversation (comptes.acces). Ensuite, le code « mot de passe
oublié » part dans Telegram, gratuit, au lieu d'un SMS.

Le bot lit ses messages en interrogeant Telegram (getUpdates, attente longue) : aucune adresse
publique n'est exposée, il marche aussi sur un site d'essai sans nom de domaine.

    uv run python -m comptes.telegram    (service comptes-telegram)

Le jeton du bot est secret : il entre dans l'adresse de chaque appel à Telegram. Aucune adresse
d'appel n'est donc écrite dans les journaux, ni recopiée dans un message d'erreur.
"""

import asyncio
import hashlib
import hmac
import json
import logging
import time
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Any
from urllib.parse import parse_qsl
from uuid import UUID

import httpx
from fastapi import FastAPI
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from comptes import acces, annuaire, codes, essai, groupes, liaisons, numero, relais_sms
from comptes.config import ParametresComptes
from comptes.models import JournalAudit, LiaisonTelegram, MessageTelegram, Utilisateur
from socle.audit import journaliser
from socle.db import creer_moteur, fabrique_sessions
from socle.journaux import configurer_journaux
from socle.sms import expediteur_pour
from socle.telephones import NumeroInvalide, afficher_telephone, normaliser_telephone

journal = logging.getLogger("comptes.telegram")
# httpx écrit l'adresse de chaque requête dans ses journaux (niveau INFO) : elle contient le jeton.
logging.getLogger("httpx").setLevel(logging.WARNING)

COMMANDES = [
    {"command": "start", "description": "Commencer"},
    {"command": "menu", "description": "Tous les outils de Yasal Santé"},
    {"command": "boutique", "description": "Ouvrir la boutique Bibou"},
    {"command": "aide", "description": "Ce que je sais faire"},
    {"command": "delier", "description": "Ne plus relier ce Telegram à mon compte"},
]

ACCUEIL = (
    "Bonjour ! Je suis le bot de Yasal Santé. Choisissez ci-dessous ce que vous cherchez.\n\n"
    "Pour recevoir ici vos codes de connexion (mot de passe oublié) et, si vous êtes bénévole, "
    "vos rappels : sur le site, ouvrez « Mon compte », puis appuyez sur « Relier Telegram »."
)
MENU = "Tous les outils de Yasal Santé. Choisissez ce que vous cherchez."
AIDE = (
    "Ce que je fais :\n"
    "• je vous ouvre tous les outils de Yasal Santé : /menu ;\n"
    "• je vous envoie vos codes de connexion quand vous avez oublié votre mot de passe ;\n"
    "• je vous rappelle vos missions et vous transmets les annonces de votre équipe.\n\n"
    "Pour relier votre compte : « Mon compte » sur le site, puis « Relier Telegram ».\n"
    "Pour le délier : /delier\n\n"
    "Je ne vous demanderai jamais votre mot de passe. Ne transférez jamais un code reçu ici."
)
LIEN_INVALIDE = (
    "Ce lien ne marche plus : il a déjà servi ou il a expiré. Sur le site, ouvrez « Mon compte » "
    "et appuyez de nouveau sur « Relier Telegram »."
)
DELIE = "C'est fait : ce Telegram n'est plus relié à votre compte. Vos codes partiront par SMS."
# Sans compte SMS, aucun code ne part par SMS : le bot ne le promet pas.
DELIE_SANS_SMS = (
    "C'est fait : ce Telegram n'est plus relié à votre compte. Mot de passe oublié ? Demandez un "
    "code à l'équipe."
)
PAS_RELIE = "Ce Telegram n'est relié à aucun compte. Pour créer le vôtre : /inscription"
DEPART_NUMERO = "numero"  # t.me/<bot>?start=numero : confirmer son numéro
PARTAGER = (
    "Pour confirmer votre numéro, appuyez sur « Partager mon numéro » en bas de l'écran. Telegram "
    "l'envoie lui-même, vous n'avez rien à taper."
)
BOUTON_NUMERO = "Partager mon numéro"
NUMERO_CONFIRME = "C'est fait : votre numéro est confirmé. Vous pouvez revenir sur le site."
NUMERO_CHANGE = "C'est fait : le numéro de votre compte est maintenant {}. Revenez sur le site."
NUMERO_AUTRE = (
    "Ce Telegram utilise le {}, ce n'est pas le numéro demandé. Pour en changer : « Mon compte » "
    "sur le site, puis « Changer mon numéro »."
)
NUMERO_PAS_LE_VOTRE = "Je n'accepte que votre propre numéro : appuyez sur « Partager mon numéro »."
NUMERO_AUSSI = "\n\nVous pouvez aussi vous connecter avec le numéro de ce Telegram."
COMPTE_CREE = (
    "Bienvenue {} ! Votre compte Yasal Santé est créé, et relié à ce Telegram. Le même numéro et "
    "le même mot de passe ouvrent tous les outils : /menu\n\n"
    "Mot de passe oublié ? Demandez un code sur le site : il arrive ici."
)
MOT_DE_PASSE_CHANGE = (
    "Le mot de passe de votre compte Yasal Santé vient de changer, et vos autres appareils sont "
    "déconnectés. Ce n'est pas vous ? Écrivez tout de suite à l'équipe."
)
CHERCHER = "\n\nVous cherchez un soin ? Écrivez-le simplement, par exemple « maternité commune 4 »."
RIEN_TROUVE = (
    "Je n'ai trouvé aucun centre pour cette demande. Essayez avec moins de mots, par exemple "
    "« maternité commune 4 » ou « pharmacie de garde »."
)
AVANT_DE_PARTIR = "Appelez avant de vous déplacer."
BOUTIQUE = "La boutique Bibou s'ouvre ici, dans Telegram : produits, panier, commande."
BOUTIQUE_ABSENTE = "La boutique n'est pas encore ouverte dans Telegram."
ETUDIANTS = (
    "Étudiants en santé : exercices, quiz, exposés et classement de votre promotion.\n\n"
    "La première fois, créez votre compte, puis entrez le code donné par votre classe."
)
STAFFS = (
    "Les staffs : chaque semaine, un étudiant présente un sujet, les autres posent leurs questions "
    "et font l'exercice, puis on corrige ensemble. Toutes les écoles de santé sont les bienvenues."
    "\n\nOuvrez l'espace, créez votre compte et choisissez votre année."
)
COMMANDE_ETUDIANTS = {"command": "etudiants", "description": "Ouvrir l'espace étudiants"}
MARCHE = (
    "Le marché Yasal : les pharmacies et boutiques santé du quartier, et Bibou. "
    "Comparez les prix, commandez, payez à la réception.\n\n"
    "Vous avez une boutique ? Ouvrez-y votre espace vendeur."
)
COMMANDE_MARCHE = {"command": "marche", "description": "Ouvrir le marché"}
INSCRIPTION = (
    "Créer votre compte Yasal Santé : gratuit, un seul compte pour tous les outils.\n\n"
    "Qui êtes-vous ?\n"
    "• Étudiant avec un code de classe : l'espace de votre promotion.\n"
    "• Étudiant sans code : le groupe de staffs de votre année, ouvert à toutes les écoles.\n"
    "• Professionnel de santé : votre diplôme sera demandé, puis vérifié.\n\n"
    "Dans la page qui s'ouvre, écrivez le numéro de ce Telegram : votre code arrive ici, puis vous "
    "choisissez votre mot de passe dans la page. Ne l'écrivez jamais ici."
)
CONNEXION = (
    "Se connecter : votre numéro (celui du compte ou celui de votre Telegram) et votre mot de "
    "passe, dans la page qui s'ouvre. Ne les écrivez jamais ici.\n\n"
    "Mot de passe oublié ? La même page vous envoie un code ici.\n\n"
    "Pas encore de compte ? /inscription"
)
DEJA_RELIE = (
    "Ce Telegram est déjà relié au compte de {} : vous n'avez pas à vous inscrire de nouveau. "
    "Choisissez votre espace.\n\nCe n'est pas vous ? /delier"
)
ESSAI = (
    "Mode test, réservé à l'administrateur. Vous êtes en ce moment : {}.\n\n"
    "Choisissez qui vous voulez être. Chaque mode est un compte à part, sans aucun droit "
    "particulier : vous voyez ce que cette personne voit."
)
ESSAI_PROPRIETAIRE = "Administrateur (mon compte)"
ESSAI_FINI = (
    "Vous êtes de nouveau vous-même : ce Telegram est relié au compte de {}. Vos codes et vos "
    "alertes arrivent de nouveau ici.\n\nPour un autre essai : /test"
)
ESSAI_ACTIF = (
    "Mode test : {}.\n\nVous êtes maintenant « {} ». Vos propres codes et alertes ne vous "
    "arrivent plus ici tant que l'essai dure.\n\n{}\n\n"
    "Changer de mode ou revenir à votre compte : /test"
)
ESSAI_ETUDIANT = (
    "Ouvrez l'espace étudiants : il vous reconnaît, sans mot de passe. Si votre propre compte "
    "s'ouvre, déconnectez-vous dans l'espace, puis rouvrez-le d'ici. Au moment de choisir le "
    "groupe, prenez l'année de ce mode. L'inscription s'accepte ensuite avec votre vrai compte, "
    "sur le site."
)
ESSAI_PROFESSIONNEL = (
    "Cet espace s'ouvre dans le navigateur, de préférence en navigation privée. La première fois, "
    "choisissez « Mot de passe oublié » avec le numéro de test {} : le code arrive ici."
)
ESSAI_STANDARD = "Les boutons ci-dessous sont ceux de tout le monde."
ESSAI_COMPLET = "Impossible de créer un compte de test de plus."
COMMANDES_COMPTE = [
    {"command": "inscription", "description": "Créer mon compte"},
    {"command": "connexion", "description": "Me connecter"},
]


def commandes(parametres: ParametresComptes) -> list[dict[str, str]]:
    """Le menu du bot ; le marché et l'espace étudiants n'y paraissent qu'une fois réglés."""
    en_plus = []
    if parametres.telegram_mini_app_marche:
        en_plus.append(COMMANDE_MARCHE)
    if parametres.telegram_mini_app_formation:
        en_plus.append(COMMANDE_ETUDIANTS)
    if boutons_statut(parametres, "inscription"):
        en_plus += COMMANDES_COMPTE
    return [COMMANDES[0], *en_plus, *COMMANDES[1:]]


def boutons_statut(parametres: ParametresComptes, page: str) -> list[dict[str, Any]]:
    """Un bouton par statut. `page` : « inscription » ou « connexion », sur le site des
    professionnels ; la mini-app des étudiants propose elle-même les deux."""
    boutons: list[dict[str, Any]] = []
    if parametres.telegram_mini_app_formation:
        classe = {"url": parametres.telegram_mini_app_formation}
        boutons = [
            {"text": "🎓 Étudiant, avec un code de classe", "web_app": classe},
            {**bouton_staffs(parametres), "text": "👥 Étudiant, groupe de mon année"},
        ]
    if site := parametres.telegram_site_professionnels:
        boutons.append({"text": "🩺 Professionnel de santé", "url": f"{site.rstrip('/')}/{page}"})
    return boutons


def boutons_menu(
    parametres: ParametresComptes, *, annuaire_ouvert: bool = False
) -> list[dict[str, Any]]:
    """Un bouton par outil réglé, dit par ce que la personne vient faire. Les mini-apps s'ouvrent
    dans Telegram, les autres sites dans le navigateur."""
    mini_apps = (
        ("👕 Tenues et broderie (Bibou)", parametres.telegram_mini_app),
        ("🛒 Acheter au marché", parametres.telegram_mini_app_marche),
        ("🎓 Réviser (étudiants)", parametres.telegram_mini_app_formation),
    )
    sites = (
        ("🔎 Trouver un soin", parametres.telegram_site_annuaire if annuaire_ouvert else ""),
        ("📣 Campagnes et bénévoles", parametres.telegram_site_campagnes),
        ("🩺 Espace des professionnels", parametres.telegram_site_professionnels),
        ("🏥 Linge et studio, pour les structures", parametres.telegram_site_prestations),
    )
    boutons = [{"text": texte, "web_app": {"url": url}} for texte, url in mini_apps if url]
    boutons += [{"text": texte, "url": url} for texte, url in sites if url]
    if equipe := bouton_equipe(parametres):
        boutons.append(equipe)
    return boutons


def bouton_equipe(parametres: ParametresComptes) -> dict[str, Any] | None:
    numero_equipe = "".join(c for c in parametres.whatsapp if c.isdigit())
    if not numero_equipe:
        return None
    return {"text": "💬 Écrire à l'équipe (WhatsApp)", "url": f"https://wa.me/{numero_equipe}"}


def bouton_marche(parametres: ParametresComptes) -> dict[str, Any]:
    return {
        "text": "Ouvrir le marché",
        "web_app": {"url": parametres.telegram_mini_app_marche},
    }


def bouton_etudiants(parametres: ParametresComptes) -> dict[str, Any]:
    return {
        "text": "Ouvrir l'espace étudiants",
        "web_app": {"url": parametres.telegram_mini_app_formation},
    }


def bouton_staffs(parametres: ParametresComptes) -> dict[str, Any]:
    return {
        "text": "Rejoindre les staffs",
        "web_app": {"url": f"{parametres.telegram_mini_app_formation}?vers=staffs"},
    }


def bouton_boutique(parametres: ParametresComptes) -> dict[str, Any] | None:
    if not parametres.telegram_mini_app:
        return None
    return {"text": "Ouvrir la boutique", "web_app": {"url": parametres.telegram_mini_app}}


def texte_relie(nom: str) -> str:
    return (
        f"C'est fait : ce Telegram est relié au compte de {nom}.\n\n"
        "Vous recevrez ici vos codes de connexion et, si vous êtes bénévole, vos rappels. "
        "Je ne vous demanderai jamais votre mot de passe. "
        "Ne transférez jamais un code reçu ici.\n\n"
        "Pour délier : /delier"
    )


class ErreurTelegram(Exception):
    """Échec d'un appel à Telegram. Le message ne contient jamais l'adresse d'appel (qui porte le
    jeton du bot)."""

    def __init__(self, methode: str, detail: str, *, bloque: bool = False) -> None:
        super().__init__(f"Telegram {methode} : {detail}")
        self.bloque = bloque  # la personne a bloqué le bot ou supprimé la conversation


class Telegram:
    """Client minimal de l'API des bots Telegram."""

    def __init__(self, jeton: str, client: httpx.AsyncClient, api: str) -> None:
        self._adresse = f"{api.rstrip('/')}/bot{jeton}/"
        self._client = client

    async def appeler(self, methode: str, **donnees: Any) -> Any:
        try:
            reponse = await self._client.post(self._adresse + methode, json=donnees)
        except httpx.HTTPError as exc:
            raise ErreurTelegram(methode, type(exc).__name__) from None
        try:
            corps = reponse.json()
        except ValueError:
            raise ErreurTelegram(methode, f"réponse illisible ({reponse.status_code})") from None
        if not corps.get("ok"):
            description = str(corps.get("description", ""))[:200]
            raise ErreurTelegram(
                methode,
                f"{reponse.status_code} {description}",
                bloque=reponse.status_code == 403,
            )
        return corps.get("result")

    async def envoyer(
        self,
        chat_id: int,
        texte: str,
        *boutons: dict[str, Any] | None,
        sujet: int | None = None,
    ) -> None:
        """Un message, et sous lui un bouton par ligne (un bouton absent, `None`, est ignoré).
        `sujet` : dans un groupe à sujets, celui où écrire."""
        donnees: dict[str, Any] = {}
        if sujet is not None:
            donnees["message_thread_id"] = sujet
        if lignes := [[bouton] for bouton in boutons if bouton is not None]:
            donnees["reply_markup"] = {"inline_keyboard": lignes}
        await self.appeler(
            "sendMessage",
            chat_id=chat_id,
            text=texte,
            link_preview_options={"is_disabled": True},
            **donnees,
        )

    async def demander_numero(self, chat_id: int, texte: str) -> None:
        """Le seul clavier où Telegram propose d'envoyer son propre numéro ; il se referme après."""
        await self.appeler(
            "sendMessage",
            chat_id=chat_id,
            text=texte,
            reply_markup={
                "keyboard": [[{"text": BOUTON_NUMERO, "request_contact": True}]],
                "one_time_keyboard": True,
                "resize_keyboard": True,
            },
        )


def verifier_init_data(jeton: str, init_data: str, age_max: int) -> dict[str, Any] | None:
    """L'utilisateur Telegram d'une mini-app, si `init_data` vient bien de Telegram pour ce bot
    (signature HMAC-SHA256, clé dérivée du jeton du bot) et a moins de `age_max` secondes ;
    sinon rien. Voir « Validating data received via the Mini App » (core.telegram.org)."""
    if not jeton or not init_data or len(init_data) > 4096:
        return None
    try:
        paires = parse_qsl(init_data, keep_blank_values=True, strict_parsing=True)
    except ValueError:
        return None
    champs = dict(paires)
    if len(champs) != len(paires):
        return None  # clé répétée
    recu = champs.pop("hash", "")
    verification = "\n".join(f"{cle}={valeur}" for cle, valeur in sorted(champs.items()))
    cle = hmac.new(b"WebAppData", jeton.encode(), hashlib.sha256).digest()
    attendu = hmac.new(cle, verification.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(attendu, recu.lower()):
        return None
    try:
        quand = int(champs.get("auth_date", ""))
        utilisateur = json.loads(champs.get("user", ""))
    except ValueError:
        return None
    maintenant = time.time()
    if quand > maintenant + 60 or maintenant - quand > age_max:
        return None
    if not isinstance(utilisateur, dict) or not isinstance(utilisateur.get("id"), int):
        return None
    return utilisateur


async def regler_bouton_boutique(bot: "Telegram", parametres: ParametresComptes) -> None:
    """Le bouton du bot (à gauche de la saisie) ouvre la mini-app de vente de Bibou."""
    if parametres.telegram_mini_app:
        await bot.appeler(
            "setChatMenuButton",
            menu_button={
                "type": "web_app",
                "text": "Boutique",
                "web_app": {"url": parametres.telegram_mini_app},
            },
        )


def client_pour(parametres: ParametresComptes, client: httpx.AsyncClient) -> Telegram:
    return Telegram(parametres.telegram_jeton.get_secret_value(), client, parametres.telegram_api)


def charge_utile(utilisateur_id: UUID, code: str) -> str:
    """Ce que le lien `t.me/<bot>?start=…` transmet au bot : lettres, chiffres et « _ »
    seulement, 64 caractères au plus (règle de Telegram)."""
    return f"{utilisateur_id.hex}_{code}"


def lien_liaison(parametres: ParametresComptes, utilisateur_id: UUID, code: str) -> str:
    return f"https://t.me/{parametres.telegram_bot}?start={charge_utile(utilisateur_id, code)}"


def nom_affiche(expediteur: dict[str, Any]) -> str:
    nom = " ".join(
        str(expediteur.get(cle, "")).strip() for cle in ("first_name", "last_name")
    ).strip()
    if expediteur.get("username"):
        nom = f"{nom} (@{expediteur['username']})".strip()
    return (nom or "Telegram")[:120]


async def chat_du_compte(session: AsyncSession, utilisateur_id: UUID) -> int | None:
    chat: int | None = await session.scalar(
        select(LiaisonTelegram.chat_id).where(LiaisonTelegram.utilisateur_id == utilisateur_id)
    )
    return chat


async def relier(
    session: AsyncSession,
    parametres: ParametresComptes,
    charge: str,
    chat_id: int,
    nom_telegram: str,
) -> Utilisateur | None:
    """Relie la conversation au compte si le code du lien est bon ; sinon rien (l'essai manqué
    est compté). Une conversation déjà reliée à un autre compte passe au nouveau."""
    compte, _, code = charge.partition("_")
    try:
        utilisateur_id = UUID(hex=compte)
    except ValueError:
        return None
    if not (len(code) == 6 and code.isdigit()):
        return None
    utilisateur = await session.get(Utilisateur, utilisateur_id, with_for_update=True)
    if utilisateur is None or not utilisateur.est_actif:
        return None
    if await codes.verifier(session, utilisateur, "telegram", code, parametres) is None:
        await session.commit()
        return None
    await acces.oublier_attente(session, chat_id)
    await liaisons.poser(session, utilisateur, chat_id, nom_telegram)
    journaliser(
        session,
        JournalAudit,
        action="telegram.relie",
        acteur_id=utilisateur.id,
        objet_type="utilisateur",
        objet_id=utilisateur.id,
    )
    await session.commit()
    return utilisateur


async def nom_relie(session: AsyncSession, chat_id: int) -> str | None:
    """Le nom du compte relié à cette conversation, s'il y en a un."""
    nom: str | None = await session.scalar(
        select(Utilisateur.nom)
        .join(LiaisonTelegram, LiaisonTelegram.utilisateur_id == Utilisateur.id)
        .where(LiaisonTelegram.chat_id == chat_id, Utilisateur.est_actif)
    )
    return nom


def boutons_essai(mode: str | None) -> list[dict[str, Any]]:
    """Les modes où l'on n'est pas déjà ; le retour à son compte vient en premier."""
    choix = [] if mode is None else [(essai.FIN, f"↩️ {ESSAI_PROPRIETAIRE}")]
    choix += [(cle, nom) for cle, nom in essai.MODES.items() if cle != mode]
    return [{"text": nom, "callback_data": f"essai:{cle}"} for cle, nom in choix]


async def proposer_essai(
    sessions: async_sessionmaker[AsyncSession], bot: Telegram, chat_id: int
) -> bool:
    """`/test`. Faux si la personne n'est pas administrateur : le bot fait alors comme si la
    commande n'existait pas."""
    async with sessions() as session:
        ici = await essai.situation(session, chat_id)
    if ici is None:
        return False
    mode = ici[1]
    nom = essai.MODES[mode] if mode else ESSAI_PROPRIETAIRE
    await bot.envoyer(chat_id, ESSAI.format(nom), *boutons_essai(mode))
    return True


async def changer_essai(
    sessions: async_sessionmaker[AsyncSession],
    bot: Telegram,
    parametres: ParametresComptes,
    appui: dict[str, Any],
) -> None:
    """Un bouton de `/test`. Le droit est vérifié à chaque appui, pas seulement à l'affichage."""
    chat_id = (appui.get("from") or {}).get("id")
    voulu = str(appui.get("data") or "").partition(":")[2]
    await bot.appeler("answerCallbackQuery", callback_query_id=appui.get("id"))
    if not isinstance(chat_id, int):
        return
    try:
        async with sessions() as session:
            fait = await essai.passer(session, chat_id, voulu)
    except essai.PlusDeNumero:
        await bot.envoyer(chat_id, ESSAI_COMPLET)
        return
    if fait is None:
        return
    compte, mode = fait
    if mode is None:
        await bot.envoyer(chat_id, ESSAI_FINI.format(compte.nom))
        return
    if mode == "professionnel":
        suite = ESSAI_PROFESSIONNEL.format(afficher_telephone(compte.telephone))
        site = parametres.telegram_site_professionnels.rstrip("/")
        adresse = f"{site}/mot-de-passe-oublie"
        boutons = [{"text": "🩺 Espace des professionnels", "url": adresse}] if site else []
    elif mode == "standard":
        suite, boutons = ESSAI_STANDARD, boutons_menu(parametres)
    else:
        suite = ESSAI_ETUDIANT
        boutons = [b for b in boutons_statut(parametres, "connexion") if "web_app" in b]
    texte = ESSAI_ACTIF.format(essai.MODES[mode], compte.nom, suite)
    await bot.envoyer(chat_id, texte, *boutons)


async def delier_conversation(session: AsyncSession, chat_id: int) -> bool:
    liaison = await session.scalar(
        select(LiaisonTelegram).where(LiaisonTelegram.chat_id == chat_id)
    )
    if liaison is None:
        return False
    await session.delete(liaison)
    journaliser(
        session,
        JournalAudit,
        action="telegram.delie",
        acteur_id=liaison.utilisateur_id,
        objet_type="utilisateur",
        objet_id=liaison.utilisateur_id,
    )
    await session.commit()
    return True


async def repondre_acces(
    bot: Telegram, parametres: ParametresComptes, chat_id: int, reponse: acces.Reponse
) -> None:
    """Une réponse de comptes.acces ; dans une mini-app, avec le bouton pour y revenir."""
    if reponse.numero:
        await bot.demander_numero(chat_id, reponse.texte)
        return
    mini_app = {
        "boutique": parametres.telegram_mini_app,
        "marche": parametres.telegram_mini_app_marche,
        "formation": parametres.telegram_mini_app_formation,
    }.get(reponse.espace or "")
    retour = {"text": "Écrire mon code", "web_app": {"url": mini_app}} if mini_app else None
    await bot.envoyer(chat_id, reponse.texte, *reponse.boutons, retour)


async def numero_partage(
    session: AsyncSession, parametres: ParametresComptes, message: dict[str, Any], chat_id: int
) -> acces.Reponse:
    """La personne a partagé sa fiche : c'est la preuve de son numéro, si c'est bien la sienne. Une
    demande d'accès (nouveau compte, mot de passe oublié) passe avant la confirmation du numéro."""
    fiche = message.get("contact") or {}
    if not fiche.get("user_id") or fiche["user_id"] != (message.get("from") or {}).get("id"):
        return acces.Reponse(NUMERO_PAS_LE_VOTRE)
    try:
        telephone = normaliser_telephone("+" + str(fiche.get("phone_number", "")).lstrip("+"))
    except NumeroInvalide:
        return acces.Reponse(NUMERO_PAS_LE_VOTRE)
    reponse = await acces.numero_donne(session, parametres, chat_id, telephone)
    if reponse is not None:
        await session.commit()
        return reponse
    return acces.Reponse(await _confirmer_numero(session, parametres, telephone, chat_id))


async def _confirmer_numero(
    session: AsyncSession, parametres: ParametresComptes, telephone: str, chat_id: int
) -> str:
    """Le numéro donné par Telegram confirme celui du compte relié, ou celui qu'il demande."""
    liaison = await session.scalar(
        select(LiaisonTelegram).where(LiaisonTelegram.chat_id == chat_id)
    )
    if liaison is None:
        return PAS_RELIE
    utilisateur = await session.get(Utilisateur, liaison.utilisateur_id, with_for_update=True)
    if utilisateur is None or not utilisateur.est_actif:
        return PAS_RELIE
    voulu = await numero.demande_en_cours(session, utilisateur) or utilisateur.telephone
    if telephone != voulu:
        reponse = NUMERO_AUTRE.format(afficher_telephone(telephone))
        # Il ouvre quand même ce compte, sauf un compte de test ou le numéro d'un autre compte.
        if not await essai.est_un_essai(
            session, utilisateur.id
        ) and await numero.noter_celui_du_telegram(session, liaison, telephone):
            await session.commit()
            reponse += NUMERO_AUSSI
        return reponse
    try:
        change = await numero.poser(session, utilisateur, telephone, moyen="telegram")
    except numero.NumeroPris:
        return numero.DEJA_PRIS
    equipe = change and await annuaire.connait(session, utilisateur)
    identite = (utilisateur.id, utilisateur.nom, telephone)
    await session.commit()
    if equipe:
        await annuaire.changer(parametres, *identite)
    return NUMERO_CHANGE.format(afficher_telephone(telephone)) if change else NUMERO_CONFIRME


def texte_centres(trouvaille: annuaire.Trouvaille) -> str:
    lignes = []
    for centre in trouvaille.centres:
        telephones = " ou ".join(
            afficher_telephone(t) for t in (centre["telephone"], centre.get("telephone_2")) if t
        )
        commune = str(centre["commune"]).replace("commune-", "commune ")
        etat = "Ouvert maintenant" if centre["ouvert_maintenant"] else "Fermé maintenant"
        lignes.append(f"{centre['nom']}\n{centre['quartier']}, {commune}. {etat}\n{telephones}")
    reste = trouvaille.total - len(trouvaille.centres)
    if reste > 0:
        lignes.append(f"Et {reste} autre{'s' if reste > 1 else ''} sur le site.")
    return "\n\n".join([*lignes, AVANT_DE_PARTIR])


async def chercher_un_centre(
    bot: Telegram, parametres: ParametresComptes, chat_id: int, texte: str
) -> bool:
    """Vrai si la phrase était une recherche et a reçu sa réponse. Elle n'est ni gardée ni écrite
    dans un journal."""
    if not texte or texte.startswith("/"):
        return False
    trouvaille = await annuaire.chercher(parametres, texte)
    if trouvaille is None or not trouvaille.compris:
        return False
    site = parametres.telegram_site_annuaire
    if trouvaille.total:
        bouton = {"text": "Ouvrir l'annuaire", "url": site} if site else None
        await bot.envoyer(chat_id, texte_centres(trouvaille), bouton)
        return True
    if not trouvaille.sante:  # « bonjour » : pas une recherche, le bot dit ce qu'il sait faire
        return False
    await bot.envoyer(chat_id, RIEN_TROUVE, bouton_equipe(parametres))
    return True


async def traiter(
    sessions: async_sessionmaker[AsyncSession],
    bot: Telegram,
    parametres: ParametresComptes,
    mise_a_jour: dict[str, Any],
) -> None:
    """Répond à un message privé ; dans un groupe, le bot se tait (voir comptes.groupes)."""
    if isinstance(demande := mise_a_jour.get("chat_join_request"), dict):
        await groupes.entree_demandee(sessions, bot, parametres, demande)
        return
    if isinstance(appui := mise_a_jour.get("callback_query"), dict):
        if str(appui.get("data") or "").startswith("essai:"):
            await changer_essai(sessions, bot, parametres, appui)
            return
        await groupes.bouton_appuye(sessions, bot, parametres, appui)
        return
    message = mise_a_jour.get("message")
    if not isinstance(message, dict):
        return
    chat = message.get("chat") or {}
    chat_id = chat.get("id")
    if not isinstance(chat_id, int):
        return
    if chat.get("type") != "private":
        await groupes.message_recu(sessions, bot, parametres, message)
        return
    if isinstance(message.get("contact"), dict):
        async with sessions() as session:
            suite = await numero_partage(session, parametres, message, chat_id)
        await repondre_acces(bot, parametres, chat_id, suite)
        return
    texte = str(message.get("text") or "").strip()
    commande, _, argument = texte.partition(" ")
    commande = commande.split("@", 1)[0].lower()  # « /start@YasalSanteBot » dans un groupe
    argument = argument.strip()

    if commande == "/start" and argument == "staffs" and parametres.telegram_mini_app_formation:
        await bot.envoyer(chat_id, STAFFS, bouton_staffs(parametres))
    elif commande == "/start" and argument.startswith(acces.DEPART):
        async with sessions() as session:
            suite = await acces.commencer(
                session,
                parametres,
                argument.removeprefix(acces.DEPART),
                chat_id,
                nom_affiche(message.get("from") or {}),
            )
            await session.commit()
        await repondre_acces(bot, parametres, chat_id, suite)
    elif commande == "/start" and argument == DEPART_NUMERO:
        async with sessions() as session:
            await acces.oublier_attente(session, chat_id)
            await session.commit()
        await bot.demander_numero(chat_id, PARTAGER)
    elif commande == "/start" and argument:
        async with sessions() as session:
            utilisateur = await relier(
                session, parametres, argument, chat_id, nom_affiche(message.get("from") or {})
            )
            a_confirmer = utilisateur is not None and (
                not utilisateur.telephone_verifie
                or await numero.demande_en_cours(session, utilisateur) is not None
            )
        if utilisateur is None:
            await bot.envoyer(chat_id, LIEN_INVALIDE)
        elif a_confirmer:
            await bot.demander_numero(chat_id, f"{texte_relie(utilisateur.nom)}\n\n{PARTAGER}")
        else:
            await bot.envoyer(chat_id, texte_relie(utilisateur.nom))
    elif commande in ("/start", "/menu"):
        trouvable = await annuaire.ouvert(parametres)
        accueil = ACCUEIL if commande == "/start" else MENU
        await bot.envoyer(
            chat_id,
            accueil + (CHERCHER if trouvable else ""),
            *boutons_menu(parametres, annuaire_ouvert=trouvable),
        )
    elif commande == "/marche" and parametres.telegram_mini_app_marche:
        await bot.envoyer(chat_id, MARCHE, bouton_marche(parametres))
    elif commande == "/etudiants" and parametres.telegram_mini_app_formation:
        await bot.envoyer(chat_id, ETUDIANTS, bouton_etudiants(parametres))
    elif commande in ("/inscription", "/connexion") and (
        boutons := boutons_statut(parametres, commande[1:])
    ):
        async with sessions() as session:
            nom = await nom_relie(session, chat_id)
        if nom is not None:
            # Déjà un compte : sur le site des professionnels, il ne reste qu'à se connecter.
            reponse = DEJA_RELIE.format(nom)
            boutons = boutons_statut(parametres, "connexion")
        else:
            reponse = INSCRIPTION if commande == "/inscription" else CONNEXION
        await bot.envoyer(chat_id, reponse, *boutons)
    elif commande == "/boutique":
        if bouton := bouton_boutique(parametres):
            await bot.envoyer(chat_id, BOUTIQUE, bouton)
        else:
            await bot.envoyer(chat_id, BOUTIQUE_ABSENTE)
    elif commande == "/delier":
        async with sessions() as session:
            delie = await delier_conversation(session, chat_id)
        fait = DELIE if parametres.sms_fournisseur != "journal" else DELIE_SANS_SMS
        await bot.envoyer(chat_id, fait if delie else PAS_RELIE)
    elif (commande == "/test" and await proposer_essai(sessions, bot, chat_id)) or (
        await chercher_un_centre(bot, parametres, chat_id, texte)
    ):
        return
    else:
        trouvable = await annuaire.ouvert(parametres)
        await bot.envoyer(
            chat_id, AIDE + (CHERCHER if trouvable else ""), bouton_equipe(parametres)
        )


async def envoyer_code(app: FastAPI, chat_id: int, texte: str, telephone: str) -> None:
    """Tâche de fond, comme l'envoi par SMS. Si Telegram refuse (bot bloqué, panne), le code
    part par SMS : la personne n'est pas laissée sans code."""
    parametres: ParametresComptes = app.state.parametres
    try:
        bot: Telegram | None = getattr(app.state, "telegram", None)
        if bot is not None:
            await bot.envoyer(chat_id, texte)
            return
        async with httpx.AsyncClient(timeout=20) as client:
            await client_pour(parametres, client).envoyer(chat_id, texte)
    except Exception as exc:  # noqa: BLE001
        journal.warning("Code non remis par Telegram, envoi par SMS : %s", exc)
        await codes.envoyer_sms(app, telephone, texte)


async def ecouter(
    parametres: ParametresComptes,
    sessions: async_sessionmaker[AsyncSession],
    bot: Telegram,
    *,
    continuer: Callable[[], bool] = lambda: True,
) -> None:
    """Lit les messages reçus par le bot, sans fin (attente longue de 50 secondes)."""
    await bot.appeler("deleteWebhook")  # getUpdates ne marche pas si une adresse est réglée
    await bot.appeler("setMyCommands", commands=commandes(parametres))
    await regler_bouton_boutique(bot, parametres)
    decalage = 0
    while continuer():
        try:
            mises_a_jour = await bot.appeler(
                "getUpdates",
                offset=decalage,
                timeout=50,
                allowed_updates=["message", "callback_query", "chat_join_request"],
            )
        except ErreurTelegram as exc:
            journal.warning("Lecture des messages impossible : %s", exc)
            await asyncio.sleep(10)
            continue
        for mise_a_jour in mises_a_jour or []:
            decalage = max(decalage, int(mise_a_jour.get("update_id", 0)) + 1)
            try:
                await traiter(sessions, bot, parametres, mise_a_jour)
            except Exception:  # noqa: BLE001 - un message mal traité n'arrête pas le bot
                journal.exception("Message Telegram non traité")


# Telegram accepte une trentaine de messages par seconde d'un bot : on reste en dessous.
PAR_LOT = 20
ESSAIS_MAX = 5


async def distribuer_un_lot(sessions: async_sessionmaker[AsyncSession], bot: Telegram) -> int:
    """Remet au plus PAR_LOT messages de la boîte d'envoi ; renvoie le nombre traité.

    Personne qui a bloqué le bot : le message est abandonné et la liaison défaite (elle ne
    servirait plus) ; autre échec : nouvel essai au lot suivant, abandon après ESSAIS_MAX."""
    async with sessions() as session:
        lot = list(
            await session.execute(
                select(MessageTelegram, LiaisonTelegram.chat_id)
                .outerjoin(
                    LiaisonTelegram,
                    LiaisonTelegram.utilisateur_id == MessageTelegram.utilisateur_id,
                )
                .where(MessageTelegram.envoye_le.is_(None), MessageTelegram.abandonne_le.is_(None))
                .order_by(MessageTelegram.cree_le)
                .limit(PAR_LOT)
                .with_for_update(of=MessageTelegram, skip_locked=True)
            )
        )
        for message, chat_id in lot:
            maintenant = datetime.now(UTC)
            if chat_id is None:  # délié entre-temps
                message.abandonne_le = maintenant
                continue
            try:
                await bot.envoyer(chat_id, message.texte, message.bouton)
                message.envoye_le = maintenant
            except ErreurTelegram as exc:
                message.essais += 1
                if exc.bloque:
                    message.abandonne_le = maintenant
                    await session.execute(
                        delete(LiaisonTelegram).where(LiaisonTelegram.chat_id == chat_id)
                    )
                    journaliser(
                        session,
                        JournalAudit,
                        action="telegram.delie",
                        objet_type="utilisateur",
                        objet_id=message.utilisateur_id,
                        details={"motif": "bot bloqué"},
                    )
                elif message.essais >= ESSAIS_MAX:
                    message.abandonne_le = maintenant
                    journal.warning("Message Telegram abandonné : %s", exc)
        await session.commit()
    return len(lot)


async def distribuer(
    sessions: async_sessionmaker[AsyncSession],
    bot: Telegram,
    *,
    continuer: Callable[[], bool] = lambda: True,
) -> None:
    """Vide la boîte d'envoi sans fin : un lot par seconde au plus."""
    while continuer():
        try:
            nombre = await distribuer_un_lot(sessions, bot)
        except Exception:  # noqa: BLE001 - base indisponible un instant : on réessaie
            journal.exception("Boîte d'envoi Telegram illisible")
            nombre = 0
        await asyncio.sleep(1 if nombre else 3)


async def principal() -> None:
    parametres = ParametresComptes()
    configurer_journaux("comptes-telegram")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    moteur = creer_moteur(parametres.database_url)
    sessions = fabrique_sessions(moteur)
    async with httpx.AsyncClient(timeout=70) as client:
        taches: list[Awaitable[None]] = []
        if parametres.sms_relais_actif:
            journal.info("Relais SMS des rappels allumé (%s)", parametres.sms_fournisseur)
            taches.append(relais_sms.distribuer(sessions, expediteur_pour(parametres, client)))
        if parametres.telegram_actif:
            bot = client_pour(parametres, client)
            moi = await bot.appeler("getMe")
            journal.info("Bot Telegram prêt : @%s", moi.get("username"))
            taches += [ecouter(parametres, sessions, bot), distribuer(sessions, bot)]
        else:
            journal.info("Bot Telegram non réglé (TELEGRAM_JETON et TELEGRAM_BOT dans infra/.env)")
        if not taches:
            await asyncio.Event().wait()  # rien à faire : le service reste là, sans redémarrer
        await asyncio.gather(*taches)


if __name__ == "__main__":
    asyncio.run(principal())
