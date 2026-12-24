"""« Mon compte » : confirmer son numéro, en changer, corriger son nom."""

import asyncio
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from comptes import annuaire, codes, numero
from comptes import second_facteur as totp
from comptes import telegram as bot
from comptes.models import JournalAudit, Utilisateur
from comptes.routes.auth import (
    CODE_INVALIDE,
    _emettre_jetons,
    _ip,
    _mot_de_passe_valide,
    _parametres,
    second_facteur_attendu,
    secret_du_compte,
)
from comptes.schemas import CodeSecondFacteur, Jetons, UtilisateurPublic
from socle.audit import journaliser
from socle.db import session_db
from socle.limites import LimiteParCompte
from socle.security import Principal, principal_requis
from socle.telephones import NumeroInvalide, afficher_telephone, normaliser_telephone

routeur = APIRouter(prefix="/api/v1/auth", tags=["mon numéro"])
AUCUN_MOYEN = (
    "Aucun code ne peut partir pour le moment, ni par SMS ni dans Telegram : écrivez à l'équipe, "
    "qui changera votre numéro."
)


class EtatNumero(BaseModel):
    telephone: str
    confirme: bool
    exige: bool = Field(description="Le site demande un numéro confirmé")
    par_sms: bool
    par_telegram: bool


class DemandeNumero(BaseModel):
    telephone: str = Field(min_length=6, max_length=30)
    mot_de_passe: str = Field(default="", max_length=128, description="Pour changer de numéro")
    second_facteur: CodeSecondFacteur | None = None


class EnvoiNumero(BaseModel):
    telephone: str
    par_sms: bool
    lien_telegram: str | None
    minutes: int


class ConfirmationNumero(BaseModel):
    code: str = Field(pattern=r"^\d{6}$")


class NouveauNom(BaseModel):
    nom: Annotated[str, Field(min_length=2, max_length=120)]


async def _compte(session: AsyncSession, principal: Principal) -> Utilisateur:
    utilisateur = await session.get(Utilisateur, principal.id, with_for_update=True)
    if utilisateur is None or not utilisateur.est_actif:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Compte introuvable")
    return utilisateur


@routeur.get("/numero", summary="Mon numéro est-il confirmé, et comment le confirmer ?")
async def etat(
    request: Request,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> EtatNumero:
    p = _parametres(request)
    u = await _compte(session, principal)
    return EtatNumero(
        telephone=u.telephone,
        confirme=u.telephone_verifie,
        exige=p.numero_exige,
        par_sms=codes.sms_en_place(request.app),
        par_telegram=p.telegram_actif,
    )


async def _prouver_qui_demande(
    request: Request, session: AsyncSession, u: Utilisateur, demande: DemandeNumero
) -> None:
    """Changer de numéro, c'est changer d'identifiant : le mot de passe, et le second code s'il est
    actif, sont redemandés."""
    if not await asyncio.to_thread(_mot_de_passe_valide, u.mot_de_passe_hash, demande.mot_de_passe):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Mot de passe incorrect")
    if not u.second_facteur_actif:
        return
    if not demande.second_facteur:
        raise second_facteur_attendu()
    pas = totp.verifier(
        secret_du_compte(request, u), demande.second_facteur, dernier_pas=u.second_facteur_pas
    )
    if pas is None:
        raise second_facteur_attendu(faux=True)
    u.second_facteur_pas = pas


@routeur.post(
    "/numero",
    summary="Recevoir de quoi confirmer mon numéro, ou un nouveau",
    dependencies=[Depends(LimiteParCompte("numero", nombre=10, secondes=3600))],
)
async def demander(
    demande: DemandeNumero,
    request: Request,
    taches: BackgroundTasks,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> EnvoiNumero:
    """Rien ne change avant la confirmation. Le même numéro : simple confirmation, sans mot de
    passe."""
    p = _parametres(request)
    u = await _compte(session, principal)
    try:
        telephone = normaliser_telephone(demande.telephone, p.region_telephone)
    except NumeroInvalide as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    if telephone != u.telephone:
        await _prouver_qui_demande(request, session, u, demande)
        if await numero.pris(session, telephone, u.id):
            raise HTTPException(status.HTTP_409_CONFLICT, numero.DEJA_PRIS)
    par_sms = codes.sms_en_place(request.app)
    if not (par_sms or p.telegram_actif):
        raise HTTPException(status.HTTP_409_CONFLICT, AUCUN_MOYEN)
    trop = HTTPException(
        status.HTTP_429_TOO_MANY_REQUESTS,
        "Trop de codes demandés en une heure. Réessayez plus tard.",
    )
    code = await codes.creer(session, u, "numero", p, telephone=telephone)
    if code is None:
        raise trop
    lien = None
    if p.telegram_actif:
        if await bot.chat_du_compte(session, u.id) is not None:
            lien = f"https://t.me/{p.telegram_bot}?start={bot.DEPART_NUMERO}"
        else:  # relier d'abord ; le bot demande le numéro aussitôt après
            liaison = await codes.creer(
                session, u, "telegram", p, validite_minutes=p.telegram_liaison_minutes
            )
            if liaison is None and not par_sms:
                raise trop
            lien = bot.lien_liaison(p, u.id, liaison) if liaison else None
    journaliser(
        session,
        JournalAudit,
        action="compte.telephone_demande",
        acteur_id=u.id,
        objet_type="utilisateur",
        objet_id=u.id,
        adresse_ip=_ip(request),
    )
    await session.commit()
    if par_sms:
        taches.add_task(
            codes.envoyer_sms,
            request.app,
            telephone,
            f"Yasal Santé : votre code est {code}. Il confirme ce numéro et expire dans "
            f"{p.code_validite_minutes} minutes. Ne le donnez à personne.",
        )
    return EnvoiNumero(
        telephone=telephone, par_sms=par_sms, lien_telegram=lien, minutes=p.code_validite_minutes
    )


@routeur.post(
    "/numero/confirmation",
    summary="Confirmer le numéro avec le code reçu par SMS",
    dependencies=[Depends(LimiteParCompte("numero_code", nombre=20, secondes=3600))],
)
async def confirmer(
    donnees: ConfirmationNumero,
    request: Request,
    response: Response,
    taches: BackgroundTasks,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> Jetons:
    p = _parametres(request)
    u = await _compte(session, principal)
    ancien = u.telephone
    preuve = await codes.verifier(session, u, "numero", donnees.code, p)
    if preuve is None or preuve.telephone is None:
        await session.commit()  # l'essai manqué est compté
        raise HTTPException(status.HTTP_400_BAD_REQUEST, CODE_INVALIDE)
    telephone = preuve.telephone
    try:
        change = await numero.poser(session, u, telephone, moyen="sms", adresse_ip=_ip(request))
    except numero.NumeroPris as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, numero.DEJA_PRIS) from exc
    jetons, _ = await _emettre_jetons(
        request,
        response,
        session,
        u,
        second_facteur=principal.second_facteur and u.second_facteur_actif,
    )
    equipe = await annuaire.connait(session, u)
    identite = (u.id, u.nom, u.telephone)
    await session.commit()
    if change:
        taches.add_task(
            codes.envoyer_sms,
            request.app,
            ancien,
            "Yasal Santé : le numéro de votre compte est maintenant "
            f"{afficher_telephone(telephone)}. Ce n'est pas vous ? Écrivez à l'équipe.",
        )
        if equipe:
            taches.add_task(annuaire.changer, p, *identite)
    return jetons


@routeur.put(
    "/nom",
    summary="Corriger mon nom",
    dependencies=[Depends(LimiteParCompte("nom", nombre=10, secondes=3600))],
)
async def corriger_nom(
    donnees: NouveauNom,
    request: Request,
    taches: BackgroundTasks,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> UtilisateurPublic:
    u = await _compte(session, principal)
    nom = " ".join(donnees.nom.split())
    if len(nom) < 2:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Écrivez votre nom")
    if nom != u.nom:
        u.nom = nom
        journaliser(
            session,
            JournalAudit,
            action="compte.nom_change",
            acteur_id=u.id,
            objet_type="utilisateur",
            objet_id=u.id,
            adresse_ip=_ip(request),
        )
        if await annuaire.connait(session, u):
            taches.add_task(annuaire.changer, _parametres(request), u.id, nom, u.telephone)
        await session.commit()
        await session.refresh(u)
    return UtilisateurPublic.model_validate(u)
