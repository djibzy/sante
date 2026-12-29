"""Créer son compte, ou retrouver son mot de passe, avec un code reçu dans Telegram.

Voir comptes.acces pour le parcours complet.
"""

import asyncio
import logging
from datetime import UTC, datetime
from typing import Literal

import httpx
from fastapi import APIRouter, BackgroundTasks, Depends, FastAPI, HTTPException, Request, Response
from fastapi import status as http
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from comptes import acces, liaisons
from comptes import second_facteur as totp
from comptes import telegram as bot
from comptes.config import LONGUEUR_EQUIPE, ROLES_EQUIPE, ParametresComptes
from comptes.models import AccesTelegram, Consentement, JournalAudit, MessageTelegram, Utilisateur
from comptes.routes.auth import (
    DEJA_UN_COMPTE,
    _emettre_jetons,
    _hacheur,
    _ip,
    _longueur_suffisante,
    _nouveau_mot_de_passe,
    _parametres,
    second_facteur_attendu,
    secret_du_compte,
)
from comptes.routes.telegram import BOT_ABSENT, utilisateur_telegram
from comptes.schemas import CodeSecondFacteur, Jetons, Langue
from socle.audit import journaliser
from socle.db import session_db
from socle.limites import LimiteDebit
from socle.telephones import NumeroInvalide, normaliser_telephone

routeur = APIRouter(prefix="/api/v1/auth/telegram/acces", tags=["telegram"])
journal = logging.getLogger("comptes.acces")

LONGUEUR = 8
CODE_INVALIDE = (
    "Ce code n'est pas le bon, ou il ne vaut plus. Prenez celui du dernier message du bot, ou "
    "demandez-en un nouveau."
)
DEMANDE_FINIE = {
    "code": "demande_finie",
    "message": "Cette demande a expiré ou a déjà servi. Recommencez avec votre numéro.",
}


class Disponible(BaseModel):
    disponible: bool
    bot: str | None = None


class DemandeAcces(BaseModel):
    telephone: str = Field(min_length=6, max_length=30, description="Le numéro de son Telegram")
    init_data: str | None = Field(
        default=None, max_length=4096, description="Dans une mini-app : les données de Telegram"
    )
    espace: Literal["boutique", "marche", "formation"] | None = Field(
        default=None, description="La mini-app où revenir"
    )


class AccesDemande(BaseModel):
    demande: str = Field(description="À garder dans la page, à redonner avec le code")
    telephone: str
    lien: str
    bot: str
    minutes: int


class RepriseAcces(BaseModel):
    init_data: str = Field(min_length=1, max_length=4096)


class CodeAcces(BaseModel):
    demande: str = Field(min_length=20, max_length=64)
    code: str = Field(pattern=r"^\d{6}$")


class CodeVerifie(BaseModel):
    nouveau: bool = Field(description="Aucun compte à ce numéro : il sera créé")
    nom: str | None = None
    longueur_min: int = LONGUEUR


class MotDePasseAcces(CodeAcces):
    mot_de_passe: str = Field(min_length=LONGUEUR, max_length=128)
    nom: str = Field(default="", max_length=120, description="Pour un nouveau compte")
    langue: Langue = "fr"
    accepte_conditions: bool = False
    second_facteur: CodeSecondFacteur | None = None


def _actif(request: Request) -> ParametresComptes:
    p = _parametres(request)
    if not p.telegram_actif:
        raise HTTPException(http.HTTP_409_CONFLICT, BOT_ABSENT)
    return p


async def _prevenir(app: FastAPI, jeton: str, chat_id: int | None, nom: str) -> None:
    """Tâche de fond : la durée de la réponse ne dit pas si ce numéro a un compte relié. Un échec
    n'arrête personne : le lien reste sur la page."""
    p: ParametresComptes = app.state.parametres
    try:
        async with app.state.sessions() as session:
            reponse: acces.Reponse
            if chat_id is not None:
                reponse = await acces.commencer(session, p, jeton, chat_id, nom)
            else:
                envoi = await acces.envoyer_d_office(session, p, jeton)
                if envoi is None:
                    return
                chat_id, reponse = envoi
            await session.commit()
        faux: bot.Telegram | None = getattr(app.state, "telegram", None)
        if faux is not None:
            await bot.repondre_acces(faux, p, chat_id, reponse)
            return
        async with httpx.AsyncClient(timeout=20) as client:
            await bot.repondre_acces(bot.client_pour(p, client), p, chat_id, reponse)
    except Exception as exc:  # noqa: BLE001
        journal.warning("Code d'accès non remis par Telegram : %s", exc)


@routeur.get("", summary="Peut-on créer son compte par Telegram sur ce site ?")
async def disponible(request: Request) -> Disponible:
    p = _parametres(request)
    return Disponible(disponible=p.telegram_actif, bot=p.telegram_bot if p.telegram_actif else None)


@routeur.post(
    "",
    status_code=http.HTTP_202_ACCEPTED,
    summary="Demander un code dans Telegram, pour créer son compte ou changer de mot de passe",
    # Comme l'inscription : une salle entière derrière la même adresse.
    dependencies=[Depends(LimiteDebit("acces_telegram", nombre=200, secondes=3600))],
)
async def demander(
    donnees: DemandeAcces,
    request: Request,
    taches: BackgroundTasks,
    session: AsyncSession = Depends(session_db),
) -> AccesDemande:
    """Même réponse, que ce numéro ait un compte ou non."""
    p = _actif(request)
    try:
        telephone = normaliser_telephone(donnees.telephone, p.region_telephone)
    except NumeroInvalide as exc:
        raise HTTPException(http.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    tg = utilisateur_telegram(request, donnees.init_data) if donnees.init_data else None
    jeton = await acces.ouvrir(session, p, telephone, espace=donnees.espace if tg else None)
    if jeton is None:
        raise HTTPException(
            http.HTTP_429_TOO_MANY_REQUESTS,
            "Trop de demandes pour ce numéro en une heure. Réessayez plus tard.",
        )
    await session.commit()
    taches.add_task(
        _prevenir,
        request.app,
        jeton,
        int(tg["id"]) if tg else None,
        bot.nom_affiche(tg) if tg else "",
    )
    return AccesDemande(
        demande=jeton,
        telephone=telephone,
        lien=acces.lien(p, jeton),
        bot=p.telegram_bot,
        minutes=p.telegram_liaison_minutes,
    )


@routeur.post(
    "/reprise",
    summary="Mini-app rouverte après avoir reçu le code : retrouver sa demande",
    dependencies=[Depends(LimiteDebit("connexion", nombre=200, secondes=600))],
)
async def reprendre(
    donnees: RepriseAcces, request: Request, session: AsyncSession = Depends(session_db)
) -> AccesDemande | None:
    p = _actif(request)
    tg = utilisateur_telegram(request, donnees.init_data)
    trouvee = await acces.reprendre(session, int(tg["id"]))
    if trouvee is None:
        return None
    jeton, demande = trouvee
    reponse = AccesDemande(
        demande=jeton,
        telephone=demande.telephone,
        lien=acces.lien(p, jeton),
        bot=p.telegram_bot,
        minutes=p.telegram_liaison_minutes,
    )
    await session.commit()
    return reponse


async def _verifier(
    session: AsyncSession, p: ParametresComptes, donnees: CodeAcces
) -> tuple[AccesTelegram, Utilisateur | None]:
    demande = await acces.lire(session, donnees.demande)
    if demande is None:
        raise HTTPException(http.HTTP_410_GONE, DEMANDE_FINIE)
    if not acces.code_bon(demande, donnees.code, p):
        await session.commit()  # l'essai manqué est compté
        raise HTTPException(http.HTTP_400_BAD_REQUEST, CODE_INVALIDE)
    compte, permis = await acces.compte_ouvert(session, demande)
    if not permis:  # le compte a changé depuis l'envoi du code
        raise HTTPException(http.HTTP_410_GONE, DEMANDE_FINIE)
    return demande, compte


@routeur.post(
    "/code",
    summary="Vérifier le code reçu dans Telegram",
    dependencies=[Depends(LimiteDebit("acces_code", nombre=300, secondes=600))],
)
async def verifier_code(
    donnees: CodeAcces, request: Request, session: AsyncSession = Depends(session_db)
) -> CodeVerifie:
    """Le code reste valable : il est redonné avec le mot de passe."""
    _, compte = await _verifier(session, _actif(request), donnees)
    if compte is None:
        return CodeVerifie(nouveau=True)
    equipe = bool(ROLES_EQUIPE.intersection(compte.roles))
    return CodeVerifie(
        nouveau=False, nom=compte.nom, longueur_min=LONGUEUR_EQUIPE if equipe else LONGUEUR
    )


async def _creer(
    session: AsyncSession, p: ParametresComptes, demande: AccesTelegram, donnees: MotDePasseAcces
) -> Utilisateur:
    nom = " ".join(donnees.nom.split())
    if len(nom) < 2:
        raise HTTPException(http.HTTP_422_UNPROCESSABLE_CONTENT, "Écrivez votre nom")
    if not donnees.accepte_conditions:
        raise HTTPException(
            http.HTTP_422_UNPROCESSABLE_CONTENT, "Il faut accepter les conditions d'utilisation"
        )
    compte = Utilisateur(
        telephone=demande.telephone,
        nom=nom,
        langue=donnees.langue,
        mot_de_passe_hash=await asyncio.to_thread(_hacheur.hash, donnees.mot_de_passe),
        roles=[],
    )
    session.add(compte)
    try:
        await session.flush()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(http.HTTP_409_CONFLICT, DEJA_UN_COMPTE) from exc
    session.add(
        Consentement(
            utilisateur_id=compte.id,
            objet="conditions_utilisation",
            version=p.version_conditions,
        )
    )
    return compte


@routeur.post(
    "/mot-de-passe",
    summary="Choisir son mot de passe avec le code reçu dans Telegram",
    dependencies=[Depends(LimiteDebit("inscription", nombre=200, secondes=3600))],
)
async def choisir_mot_de_passe(
    donnees: MotDePasseAcces,
    request: Request,
    response: Response,
    session: AsyncSession = Depends(session_db),
) -> Jetons:
    """Crée le compte, ou change le mot de passe de celui qui existe (ses autres sessions sont
    coupées). Dans les deux cas, la personne est connectée et ce Telegram est relié."""
    p = _actif(request)
    demande, compte = await _verifier(session, p, donnees)
    nouveau = compte is None
    protege = False
    if compte is None:
        compte = await _creer(session, p, demande, donnees)
    else:
        _longueur_suffisante(compte, donnees.mot_de_passe)
        protege = compte.second_facteur_actif
        if protege:
            if not donnees.second_facteur:
                raise second_facteur_attendu()
            pas = totp.verifier(
                secret_du_compte(request, compte),
                donnees.second_facteur,
                dernier_pas=compte.second_facteur_pas,
            )
            if pas is None:
                acces.essai_manque(demande, p)
                await session.commit()
                raise second_facteur_attendu(faux=True)
            compte.second_facteur_pas = pas
        await _nouveau_mot_de_passe(session, compte, donnees.mot_de_passe)
    maintenant = datetime.now(UTC)
    demande.utilise_le = maintenant
    compte.derniere_connexion = maintenant
    if demande.par_contact and compte.telephone == demande.telephone:
        compte.telephone_verifie_le = maintenant
    assert demande.chat_id is not None  # le code n'est donné que dans une conversation
    await liaisons.poser(
        session,
        compte,
        demande.chat_id,
        demande.nom_telegram or "Telegram",
        telephone=demande.telephone if demande.par_contact else None,
    )
    journaliser(
        session,
        JournalAudit,
        action="compte.cree" if nouveau else "mot_de_passe.reinitialise",
        acteur_id=compte.id,
        objet_type="utilisateur",
        objet_id=compte.id,
        details={"moyen": "telegram"},
        adresse_ip=_ip(request),
    )
    session.add(
        MessageTelegram(
            utilisateur_id=compte.id,
            source="comptes",
            texte=bot.COMPTE_CREE.format(compte.nom) if nouveau else bot.MOT_DE_PASSE_CHANGE,
        )
    )
    jetons, _ = await _emettre_jetons(
        request, response, session, compte, "navigateur", second_facteur=protege
    )
    await session.commit()
    return jetons
