"""Le bot dans les groupes Telegram d'un produit (d'abord les staffs de Formation).

Le bot reste muet dans un groupe : il n'y répond à aucune discussion et n'en garde rien. Il n'y
fait que ce qu'un produit lui demande (`agir`), et transmet au produit trois choses seulement :

- un code de liaison tapé dans le groupe (`/start <code>`) : ce groupe est à ce produit ; dans un
  groupe à sujets, le bot n'écrira que dans le sujet où le code a été tapé ;
- une demande d'entrée : le produit dit si ce compte peut entrer ;
- un bouton appuyé sous un message du bot : le produit répond par une phrase.

Le produit ne reçoit jamais un numéro de conversation Telegram : il connaît un groupe par
l'identifiant donné ici, une personne par son compte.
"""

import logging
from typing import TYPE_CHECKING, Any, Literal
from uuid import UUID

import httpx
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from comptes.config import ParametresComptes
from comptes.models import GroupeTelegram, JournalAudit, LiaisonTelegram
from socle.audit import journaliser

if TYPE_CHECKING:
    from comptes.telegram import Telegram

journal = logging.getLogger("comptes.groupes")

# Ce que l'équipe accorde au bot en l'ajoutant (lien « startgroup » de Telegram) : fermer et
# rouvrir la parole, faire entrer, épingler, donner la parole à l'exposant.
DROITS = "restrict_members+invite_users+pin_messages+promote_members"
PANNE = "Un souci de notre côté : réessayez dans quelques minutes."
SANS_COMPTE = (
    "Reliez d'abord Telegram à votre compte : ouvrez ma conversation privée et envoyez /etudiants."
)
PAROLE = (
    "can_send_messages",
    "can_send_audios",
    "can_send_documents",
    "can_send_photos",
    "can_send_videos",
    "can_send_video_notes",
    "can_send_voice_notes",
    "can_send_polls",
    "can_send_other_messages",
    "can_add_web_page_previews",
)


class ReponseProduit(BaseModel):
    """Ce que le produit répond à un événement."""

    accepter: bool = False
    texte: str = Field(default="", max_length=4000)  # à la personne, ou au groupe s'il est relié
    texte_groupe: str = Field(default="", max_length=4000)
    alerte: bool = False  # bouton : la phrase s'affiche dans une fenêtre à fermer


async def transmettre(parametres: ParametresComptes, corps: dict[str, Any]) -> ReponseProduit:
    """Donne l'événement à Formation. Lève httpx.HTTPError si le service ne répond pas."""
    if not parametres.url_formation:
        raise httpx.ConnectError("Formation non réglée")
    async with httpx.AsyncClient(timeout=5) as client:
        reponse = await client.post(
            parametres.url_formation.rstrip("/") + "/interne/v1/telegram/evenements",
            headers={"X-Cle-Service": parametres.cle_services.get_secret_value()},
            json=corps,
        )
    reponse.raise_for_status()
    try:
        return ReponseProduit.model_validate(reponse.json())
    except (ValueError, ValidationError):
        raise httpx.DecodingError("réponse illisible") from None


async def _compte(session: AsyncSession, telegram_id: object) -> UUID | None:
    """Le compte relié à cette personne : sa conversation privée a son numéro Telegram."""
    if not isinstance(telegram_id, int):
        return None
    compte: UUID | None = await session.scalar(
        select(LiaisonTelegram.utilisateur_id).where(LiaisonTelegram.chat_id == telegram_id)
    )
    return compte


async def message_recu(
    sessions: async_sessionmaker[AsyncSession],
    bot: "Telegram",
    parametres: ParametresComptes,
    message: dict[str, Any],
) -> None:
    """Un message d'un groupe. Tout est ignoré, sauf la liaison du groupe et son changement de
    numéro (Telegram en donne un nouveau quand un petit groupe devient grand)."""
    chat_id = message["chat"]["id"]
    nouveau = message.get("migrate_to_chat_id")
    if isinstance(nouveau, int):
        async with sessions() as session:
            await session.execute(delete(GroupeTelegram).where(GroupeTelegram.chat_id == nouveau))
            await session.execute(
                update(GroupeTelegram)
                .where(GroupeTelegram.chat_id == chat_id)
                .values(chat_id=nouveau)
            )
            await session.commit()
        return
    commande, _, code = str(message.get("text") or "").strip().partition(" ")
    nom, _, destinataire = commande.partition("@")
    if nom.lower() != "/start" or not code.strip():
        return
    if destinataire and destinataire.lower() != parametres.telegram_bot.lower():
        return
    # Hors d'un groupe à sujets, Telegram donne aussi un `message_thread_id` aux simples réponses.
    sujet = message.get("message_thread_id") if message.get("is_topic_message") else None
    await _relier(sessions, bot, parametres, message["chat"], sujet, code.strip()[:64])


async def _relier(
    sessions: async_sessionmaker[AsyncSession],
    bot: "Telegram",
    parametres: ParametresComptes,
    chat: dict[str, Any],
    sujet: int | None,
    code: str,
) -> None:
    titre = str(chat.get("title") or "Groupe")[:160]
    async with sessions() as session:
        groupe = await session.scalar(
            select(GroupeTelegram).where(GroupeTelegram.chat_id == chat["id"])
        )
        nouveau = groupe is None
        if groupe is None:
            groupe = GroupeTelegram(chat_id=chat["id"], titre=titre, source="formation")
            session.add(groupe)
        groupe.titre = titre
        await session.commit()
        try:
            reponse = await transmettre(
                parametres,
                {"type": "relier", "groupe_id": str(groupe.id), "titre": titre, "code": code},
            )
        except httpx.HTTPError as exc:
            journal.warning("Liaison de groupe non transmise : %s", type(exc).__name__)
            reponse = ReponseProduit(texte=PANNE)
        if reponse.accepter:
            groupe.sujet_id = sujet
            journaliser(
                session,
                JournalAudit,
                action="telegram.groupe_relie",
                objet_type="groupe_telegram",
                objet_id=groupe.id,
                details={"source": groupe.source},
            )
        elif nouveau:
            await session.delete(groupe)
        await session.commit()
    if reponse.texte:
        await bot.envoyer(chat["id"], reponse.texte, sujet=sujet)


async def entree_demandee(
    sessions: async_sessionmaker[AsyncSession],
    bot: "Telegram",
    parametres: ParametresComptes,
    demande: dict[str, Any],
) -> None:
    """Le produit dit si la personne peut entrer. Refusée, elle apprend pourquoi en privé (Telegram
    laisse cinq minutes pour lui écrire, même si elle n'a jamais ouvert le bot)."""
    from comptes.telegram import ErreurTelegram

    chat_id = (demande.get("chat") or {}).get("id")
    personne = (demande.get("from") or {}).get("id")
    if not isinstance(chat_id, int) or not isinstance(personne, int):
        return
    async with sessions() as session:
        groupe = await session.scalar(
            select(GroupeTelegram).where(GroupeTelegram.chat_id == chat_id)
        )
        if groupe is None:
            return  # un groupe que le bot ne tient pas : ses administrateurs décident
        compte = await _compte(session, personne)
    try:
        reponse = await transmettre(
            parametres,
            {
                "type": "entree",
                "groupe_id": str(groupe.id),
                "compte_id": str(compte) if compte else None,
            },
        )
    except httpx.HTTPError as exc:
        journal.warning("Demande d'entrée non transmise : %s", type(exc).__name__)
        reponse = ReponseProduit(texte=PANNE)
    methode = "approveChatJoinRequest" if reponse.accepter else "declineChatJoinRequest"
    await bot.appeler(methode, chat_id=chat_id, user_id=personne)
    if reponse.texte:
        try:
            await bot.envoyer(int(demande.get("user_chat_id") or personne), reponse.texte)
        except ErreurTelegram as exc:
            journal.info("Réponse à une demande d'entrée non remise : %s", exc)
    if reponse.accepter and reponse.texte_groupe:
        await bot.envoyer(chat_id, reponse.texte_groupe, sujet=groupe.sujet_id)


async def bouton_appuye(
    sessions: async_sessionmaker[AsyncSession],
    bot: "Telegram",
    parametres: ParametresComptes,
    appui: dict[str, Any],
) -> None:
    produit, _, donnee = str(appui.get("data") or "").partition(":")
    reponse = ReponseProduit(texte=SANS_COMPTE, alerte=True)
    if produit != "formation":
        reponse = ReponseProduit()
    else:
        async with sessions() as session:
            compte = await _compte(session, (appui.get("from") or {}).get("id"))
        if compte is not None:
            corps = {"type": "bouton", "compte_id": str(compte), "donnee": donnee}
            try:
                reponse = await transmettre(parametres, corps)
            except httpx.HTTPError as exc:
                journal.warning("Bouton non transmis : %s", type(exc).__name__)
                reponse = ReponseProduit(texte=PANNE, alerte=True)
    await bot.appeler(
        "answerCallbackQuery",
        callback_query_id=appui.get("id"),
        text=reponse.texte[:200],  # limite de Telegram
        show_alert=reponse.alerte,
    )


class Bouton(BaseModel):
    """Un bouton sous un message : il renvoie `donnee` au produit, ouvre une adresse, ou ouvre la
    conversation privée avec le bot (`commencer` : ce que le bot reçoit alors)."""

    texte: str = Field(min_length=1, max_length=60)
    donnee: str | None = Field(default=None, pattern=r"^[a-z0-9:]{1,50}$")
    url: str | None = Field(default=None, pattern=r"^https://\S+$", max_length=500)
    commencer: str | None = Field(default=None, pattern=r"^[a-z]{3,30}$")

    def pour_telegram(self, source: str, nom_bot: str) -> dict[str, Any]:
        if self.donnee:
            return {"text": self.texte, "callback_data": f"{source}:{self.donnee}"}
        url = self.url or f"https://t.me/{nom_bot}?start={self.commencer or ''}"
        return {"text": self.texte, "url": url}


class ActionGroupe(BaseModel):
    source: str = Field(pattern=r"^[a-z]{3,30}$")
    action: Literal["message", "detacher", "ecriture", "parole", "exclure", "lien"]
    texte: str = Field(default="", max_length=4000)
    boutons: list[list[Bouton]] = Field(default=[], max_length=10)
    epingler: bool = False
    message_id: int | None = None  # detacher
    ouverte: bool = True  # ecriture, parole
    compte_id: UUID | None = None  # parole, exclure


class BilanAction(BaseModel):
    message_id: int | None = None
    lien: str = ""


async def agir(
    session: AsyncSession,
    bot: "Telegram",
    nom_bot: str,
    groupe: GroupeTelegram,
    demande: ActionGroupe,
) -> BilanAction:
    """Fait une seule chose dans le groupe. Lève ErreurTelegram si Telegram refuse."""
    from comptes.telegram import ErreurTelegram

    chat = groupe.chat_id
    if demande.action == "message":
        donnees: dict[str, Any] = {}
        if groupe.sujet_id is not None:
            donnees["message_thread_id"] = groupe.sujet_id
        if demande.boutons:
            donnees["reply_markup"] = {
                "inline_keyboard": [
                    [b.pour_telegram(demande.source, nom_bot) for b in rangee]
                    for rangee in demande.boutons
                ]
            }
        envoye = await bot.appeler(
            "sendMessage",
            chat_id=chat,
            text=demande.texte,
            link_preview_options={"is_disabled": True},
            **donnees,
        )
        numero = envoye.get("message_id") if isinstance(envoye, dict) else None
        if demande.epingler and numero:
            try:
                await bot.appeler("pinChatMessage", chat_id=chat, message_id=numero)
            except ErreurTelegram as exc:  # le message est parti : ne pas l'envoyer deux fois
                journal.info("Message non épinglé : %s", exc)
        return BilanAction(message_id=numero)
    if demande.action == "detacher":
        await bot.appeler("unpinChatMessage", chat_id=chat, message_id=demande.message_id)
    elif demande.action == "ecriture":
        await _regler_ecriture(session, bot, groupe, demande.ouverte)
    elif demande.action == "lien":
        lien = await bot.appeler(
            "createChatInviteLink", chat_id=chat, name="Staffs", creates_join_request=True
        )
        return BilanAction(lien=str(lien["invite_link"]))
    else:
        personne = await session.scalar(
            select(LiaisonTelegram.chat_id).where(
                LiaisonTelegram.utilisateur_id == demande.compte_id
            )
        )
        if personne is None:
            raise ErreurTelegram(demande.action, "compte non relié")
        if demande.action == "parole":
            await _regler_parole(bot, chat, personne, demande.ouverte)
        else:
            await bot.appeler("banChatMember", chat_id=chat, user_id=personne)
            # Sortie sans interdiction : acceptée de nouveau, la personne pourra revenir.
            await bot.appeler(
                "unbanChatMember", chat_id=chat, user_id=personne, only_if_banned=True
            )
    return BilanAction()


async def _regler_ecriture(
    session: AsyncSession, bot: "Telegram", groupe: GroupeTelegram, ouverte: bool
) -> None:
    """Fermer garde les réglages du groupe ; rouvrir les rend tels quels. Sans fermeture d'avant,
    rouvrir ne touche à rien."""
    if ouverte:
        if groupe.permissions is None:
            return
        permissions = groupe.permissions
    else:
        permissions = dict.fromkeys(PAROLE, False)
        if groupe.permissions is None:
            details = await bot.appeler("getChat", chat_id=groupe.chat_id)
            groupe.permissions = (details or {}).get("permissions") or dict.fromkeys(PAROLE, True)
            await session.commit()
    await bot.appeler(
        "setChatPermissions",
        chat_id=groupe.chat_id,
        permissions=permissions,
        use_independent_chat_permissions=True,
    )
    if ouverte:
        groupe.permissions = None
        await session.commit()


async def _regler_parole(bot: "Telegram", chat: int, personne: int, ouverte: bool) -> None:
    """Dans un groupe fermé, seuls les administrateurs écrivent : l'exposant le devient, sans
    aucun pouvoir sur les autres, puis redevient membre. Un vrai administrateur le reste."""
    membre = await bot.appeler("getChatMember", chat_id=chat, user_id=personne)
    role = membre.get("status")
    if role == "creator" or (role == "administrator" and (ouverte or _pouvoirs(membre))):
        return
    if role not in ("administrator", "member", "restricted"):
        from comptes.telegram import ErreurTelegram

        raise ErreurTelegram("parole", "la personne n'est pas dans le groupe")
    await bot.appeler("promoteChatMember", chat_id=chat, user_id=personne, can_manage_chat=ouverte)


def _pouvoirs(membre: dict[str, Any]) -> bool:
    """Vrai si cette personne a plus que le droit donné par le bot : un humain l'a nommée."""
    return any(
        bool(valeur)
        for cle, valeur in membre.items()
        if cle.startswith("can_") and cle not in ("can_be_edited", "can_manage_chat")
    )


class EtatGroupe(BaseModel):
    titre: str
    administrateur: bool
    manquants: list[str]  # les droits à accorder encore, en clair
    membres: int


DROITS_LUS = {
    "can_restrict_members": "restreindre les membres",
    "can_invite_users": "inviter par un lien",
    "can_pin_messages": "épingler les messages",
    "can_promote_members": "ajouter des administrateurs",
}


async def etat(
    bot: "Telegram", parametres: ParametresComptes, groupe: GroupeTelegram
) -> EtatGroupe:
    moi = int(parametres.telegram_jeton.get_secret_value().partition(":")[0])
    membre = await bot.appeler("getChatMember", chat_id=groupe.chat_id, user_id=moi)
    membres = await bot.appeler("getChatMemberCount", chat_id=groupe.chat_id)
    return EtatGroupe(
        titre=groupe.titre,
        administrateur=membre.get("status") == "administrator",
        manquants=[nom for cle, nom in DROITS_LUS.items() if not membre.get(cle)],
        membres=int(membres),
    )
