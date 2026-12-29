"""Créer son compte, ou retrouver son mot de passe, par Telegram.

1. Sur le site ou dans une mini-app, la personne écrit son numéro. Le site reçoit un jeton, et le
   lien `t.me/<bot>?start=acces-<jeton>`.
2. Le bot vérifie que ce numéro est bien le sien, puis lui donne un code à 6 chiffres. La preuve :
   Telegram partage lui-même le numéro (« Partager mon numéro »), ou ce Telegram est déjà relié au
   compte de ce numéro ; dans ce second cas, le code part tout de suite, sans rien ouvrir.
3. De retour sur la page, le code permet de choisir son mot de passe : celui d'un nouveau compte,
   ou le nouveau mot de passe du compte qui existe déjà. Ce Telegram y est alors relié.

Un bot ne peut pas écrire le premier à quelqu'un : la première fois passe donc par le lien.

Il faut à la fois le jeton (resté dans le navigateur) et le code (reçu dans Telegram). La page
répond pareil, que le numéro ait un compte ou non, tant que le code n'est pas donné.
"""

import hashlib
import hmac
import secrets
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from comptes import essai, numero
from comptes.config import ROLES_EQUIPE, ParametresComptes
from comptes.models import AccesTelegram, LiaisonTelegram, Utilisateur
from socle.telephones import afficher_telephone

DEPART = "acces-"  # t.me/<bot>?start=acces-<jeton>
DEMANDES_PAR_HEURE = 10  # par numéro
ENVOIS_MAX = 3  # codes donnés pour une même demande

EXPIRE = (
    "Cette demande ne marche plus : elle a déjà servi ou elle a expiré. Revenez sur la page et "
    "recommencez avec votre numéro."
)
PARTAGER = (
    "Pour recevoir votre code, appuyez sur « Partager mon numéro » en bas de l'écran. Telegram "
    "l'envoie lui-même, vous n'avez rien à taper.\n\n"
    "Vous n'avez rien demandé sur Yasal Santé ? N'appuyez pas."
)
CODE = (
    "Votre code Yasal Santé : {}\n\n"
    "Écrivez-le dans la page où vous avez donné le numéro {}, puis choisissez votre mot de passe. "
    "Il vaut {} minutes.\n\n"
    "Ne le donnez à personne, même à quelqu'un qui dit être de l'équipe. "
    "Vous n'avez rien demandé ? Ignorez ce message."
)
AUTRE_NUMERO = (
    "Ce Telegram utilise le {}, et vous avez écrit le {} sur la page. Revenez sur la page et "
    "écrivez le numéro de ce Telegram."
)
AUTRE_TELEGRAM = (
    "Ce numéro a déjà un compte, qui ne s'ouvre pas avec ce Telegram. Connectez-vous avec "
    "votre mot de passe, ou demandez un code à l'équipe."
)
EN_ESSAI = "Vous êtes en mode test. Revenez d'abord à votre compte : /test"
TROP_DE_CODES = "Trop de codes demandés. Revenez sur la page et recommencez avec votre numéro."


@dataclass
class Reponse:
    """Ce que le bot répond. `numero` : avec le clavier « Partager mon numéro ». `espace` : la
    mini-app où revenir."""

    texte: str
    numero: bool = False
    boutons: list[dict[str, Any]] = field(default_factory=list)
    espace: str | None = None


def empreinte(jeton: str) -> str:
    return hashlib.sha256(jeton.encode()).hexdigest()


def _empreinte_code(acces: AccesTelegram, code: str) -> str:
    return hashlib.sha256(f"{acces.id}:{code}".encode()).hexdigest()


def lien(parametres: ParametresComptes, jeton: str) -> str:
    return f"https://t.me/{parametres.telegram_bot}?start={DEPART}{jeton}"


def _echeance(parametres: ParametresComptes) -> datetime:
    return datetime.now(UTC) + timedelta(minutes=parametres.telegram_liaison_minutes)


async def ouvrir(
    session: AsyncSession,
    parametres: ParametresComptes,
    telephone: str,
    *,
    espace: str | None = None,
) -> str | None:
    """Une nouvelle demande : son jeton, ou rien si ce numéro en a trop fait en une heure."""
    recentes = await session.scalar(
        select(func.count())
        .select_from(AccesTelegram)
        .where(
            AccesTelegram.telephone == telephone,
            AccesTelegram.cree_le >= datetime.now(UTC) - timedelta(hours=1),
        )
    )
    if (recentes or 0) >= DEMANDES_PAR_HEURE:
        return None
    jeton = secrets.token_urlsafe(24)
    session.add(
        AccesTelegram(
            jeton_empreinte=empreinte(jeton),
            telephone=telephone,
            espace=espace,
            expire_le=_echeance(parametres),
        )
    )
    return jeton


async def lire(session: AsyncSession, jeton: str) -> AccesTelegram | None:
    """La demande de ce jeton, verrouillée, si elle peut encore servir."""
    acces: AccesTelegram | None = await session.scalar(
        select(AccesTelegram)
        .where(
            AccesTelegram.jeton_empreinte == empreinte(jeton),
            AccesTelegram.utilise_le.is_(None),
            AccesTelegram.expire_le > datetime.now(UTC),
        )
        .with_for_update()
    )
    return acces


async def reprendre(session: AsyncSession, chat_id: int) -> tuple[str, AccesTelegram] | None:
    """La mini-app a été fermée pour aller chercher le code : elle retrouve sa demande, avec un
    nouveau jeton. La signature de Telegram a prouvé la conversation."""
    acces = await session.scalar(
        select(AccesTelegram)
        .where(
            AccesTelegram.chat_id == chat_id,
            AccesTelegram.espace.is_not(None),
            AccesTelegram.prouve_le.is_not(None),
            AccesTelegram.utilise_le.is_(None),
            AccesTelegram.expire_le > datetime.now(UTC),
        )
        .order_by(AccesTelegram.cree_le.desc())
        .limit(1)
        .with_for_update()
    )
    if acces is None:
        return None
    jeton = secrets.token_urlsafe(24)
    acces.jeton_empreinte = empreinte(jeton)
    return jeton, acces


async def codes_envoyes_d_office(session: AsyncSession, telephone: str) -> int:
    """Demandes de la dernière heure qui ont déjà fait partir un code vers ce numéro : le bot n'est
    pas un moyen de harceler quelqu'un."""
    nombre = await session.scalar(
        select(func.count())
        .select_from(AccesTelegram)
        .where(
            AccesTelegram.telephone == telephone,
            AccesTelegram.envois > 0,
            AccesTelegram.cree_le >= datetime.now(UTC) - timedelta(hours=1),
        )
    )
    return nombre or 0


async def oublier_attente(session: AsyncSession, chat_id: int) -> None:
    """La personne fait autre chose avec le bot : le numéro qu'elle partagera n'est plus pour une
    ancienne demande."""
    await session.execute(
        update(AccesTelegram)
        .where(AccesTelegram.chat_id == chat_id, AccesTelegram.prouve_le.is_(None))
        .values(chat_id=None)
    )


async def _liaison(session: AsyncSession, chat_id: int) -> LiaisonTelegram | None:
    liaison: LiaisonTelegram | None = await session.scalar(
        select(LiaisonTelegram).where(LiaisonTelegram.chat_id == chat_id)
    )
    return liaison


async def _en_essai(session: AsyncSession, liaison: LiaisonTelegram | None) -> bool:
    return liaison is not None and await essai.est_un_essai(session, liaison.utilisateur_id)


async def compte_ouvert(
    session: AsyncSession, acces: AccesTelegram
) -> tuple[Utilisateur | None, bool]:
    """Le compte que cette demande ouvre (rien : il sera créé), et si elle en a le droit.

    Le numéro donné par Telegram ne suffit pas pour un compte de l'équipe, ni pour un compte déjà
    relié à un autre Telegram : un Telegram peut survivre à une carte SIM rendue à l'opérateur."""
    compte = await numero.trouver(session, acces.telephone, verrou=True)
    if compte is None:
        return None, acces.par_contact
    chat = await session.scalar(
        select(LiaisonTelegram.chat_id).where(LiaisonTelegram.utilisateur_id == compte.id)
    )
    if not compte.est_actif:
        return compte, False
    if chat is not None:
        return compte, chat == acces.chat_id
    return compte, acces.par_contact and not ROLES_EQUIPE.intersection(compte.roles)


def _donner_code(acces: AccesTelegram, parametres: ParametresComptes) -> Reponse:
    if acces.envois >= ENVOIS_MAX:
        return Reponse(TROP_DE_CODES)
    code = f"{secrets.randbelow(10**6):06d}"
    maintenant = datetime.now(UTC)
    acces.code_empreinte = _empreinte_code(acces, code)
    acces.essais = 0
    acces.envois += 1
    acces.prouve_le = acces.prouve_le or maintenant
    acces.expire_le = _echeance(parametres)
    texte = CODE.format(
        code, afficher_telephone(acces.telephone), parametres.telegram_liaison_minutes
    )
    copier = {"text": "Copier le code", "copy_text": {"text": code}}
    return Reponse(texte, boutons=[copier], espace=acces.espace)


async def commencer(
    session: AsyncSession,
    parametres: ParametresComptes,
    jeton: str,
    chat_id: int,
    nom_telegram: str,
) -> Reponse:
    """La conversation s'ouvre pour cette demande (lien suivi, ou mini-app)."""
    acces = await lire(session, jeton)
    ailleurs = acces is not None and acces.prouve_le is not None and acces.chat_id != chat_id
    if acces is None or (ailleurs and acces.par_contact):
        return Reponse(EXPIRE)
    liaison = await _liaison(session, chat_id)
    if await _en_essai(session, liaison):
        return Reponse(EN_ESSAI)
    await oublier_attente(session, chat_id)
    if ailleurs:
        # Un code est parti d'office vers le Telegram relié, mais la personne en ouvre un autre :
        # celui-ci doit prouver le numéro.
        acces.prouve_le = acces.code_empreinte = None
    acces.chat_id, acces.nom_telegram = chat_id, nom_telegram
    await session.flush()
    if acces.prouve_le is None:
        compte, permis = await compte_ouvert(session, acces)
        if compte is None or not permis:
            return Reponse(PARTAGER, numero=True)
    return _donner_code(acces, parametres)


async def envoyer_d_office(
    session: AsyncSession, parametres: ParametresComptes, jeton: str
) -> tuple[int, Reponse] | None:
    """Le compte de ce numéro est déjà relié : son code part tout de suite. Sinon rien."""
    acces = await lire(session, jeton)
    if acces is None or acces.prouve_le is not None:
        return None
    if await codes_envoyes_d_office(session, acces.telephone) >= parametres.codes_par_heure:
        return None
    compte = await numero.trouver(session, acces.telephone)
    if compte is None or not compte.est_actif:
        return None
    liaison = await session.scalar(
        select(LiaisonTelegram).where(LiaisonTelegram.utilisateur_id == compte.id)
    )
    if liaison is None:
        return None
    acces.chat_id, acces.nom_telegram = liaison.chat_id, liaison.nom_telegram
    return liaison.chat_id, _donner_code(acces, parametres)


async def numero_donne(
    session: AsyncSession, parametres: ParametresComptes, chat_id: int, telephone: str
) -> Reponse | None:
    """Telegram vient de donner le numéro de la personne. Rien si aucune demande ne l'attend."""
    acces = await session.scalar(
        select(AccesTelegram)
        .where(
            AccesTelegram.chat_id == chat_id,
            AccesTelegram.prouve_le.is_(None),
            AccesTelegram.utilise_le.is_(None),
            AccesTelegram.expire_le > datetime.now(UTC),
        )
        .order_by(AccesTelegram.cree_le.desc())
        .limit(1)
        .with_for_update()
    )
    if acces is None:
        return None
    if telephone != acces.telephone:
        return Reponse(
            AUTRE_NUMERO.format(afficher_telephone(telephone), afficher_telephone(acces.telephone))
        )
    # Un numéro n'a qu'un Telegram : celui d'une liaison plus ancienne n'est plus le bon.
    await session.execute(
        update(LiaisonTelegram)
        .where(LiaisonTelegram.telephone == telephone, LiaisonTelegram.chat_id != chat_id)
        .values(telephone=None)
    )
    liaison = await _liaison(session, chat_id)
    if await _en_essai(session, liaison):
        return Reponse(EN_ESSAI)
    if liaison is not None and await numero.trouver(session, telephone) is None:
        # Compte créé avec un autre numéro : c'est la même personne, pas un second compte.
        await numero.noter_celui_du_telegram(session, liaison, telephone)
    acces.par_contact = True
    _, permis = await compte_ouvert(session, acces)
    if not permis:
        return Reponse(AUTRE_TELEGRAM)
    return _donner_code(acces, parametres)


def code_bon(acces: AccesTelegram, code: str, parametres: ParametresComptes) -> bool:
    """Compare le code ; une erreur compte un essai, et le dernier essai annule le code."""
    if acces.code_empreinte is None or acces.prouve_le is None:
        return False
    if hmac.compare_digest(acces.code_empreinte, _empreinte_code(acces, code)):
        return True
    essai_manque(acces, parametres)
    return False


def essai_manque(acces: AccesTelegram, parametres: ParametresComptes) -> None:
    acces.essais += 1
    if acces.essais >= parametres.code_essais_max:
        acces.code_empreinte = None
