"""Second code de connexion (application d'authentification) : le préparer, l'activer, le retirer.

Chacun peut l'activer sur son compte ; il est attendu des comptes qui voient les données des
autres (équipe, pilotage d'une campagne). Une fois actif, la connexion demande le mot de passe
puis le code du moment ; « mot de passe oublié » le demande aussi, en plus du code reçu par SMS.

Téléphone perdu : l'exploitant retire le second facteur depuis le serveur, après avoir vérifié
qui demande (`python -m comptes.outils retirer-second-facteur`).
"""

import asyncio
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from comptes import second_facteur as totp
from comptes.coffre import Coffre
from comptes.models import JetonRafraichissement, JournalAudit, Utilisateur
from comptes.routes.auth import (
    CODE_FAUX,
    _emettre_jetons,
    _ip,
    _mot_de_passe_valide,
    _parametres,
    secret_du_compte,
)
from comptes.schemas import (
    ActivationSecondFacteur,
    CleSecondFacteur,
    EtatSecondFacteur,
    Jetons,
    MotDePasseActuel,
    RetraitSecondFacteur,
)
from socle.audit import journaliser
from socle.db import session_db
from socle.limites import LimiteParCompte
from socle.security import Principal, principal_requis
from socle.telephones import afficher_telephone

routeur = APIRouter(prefix="/api/v1/auth/second-facteur", tags=["second facteur"])
# Par compte : ces routes demandent le mot de passe ou un code, elles ne doivent pas servir à
# les deviner depuis une session ouverte.
LIMITE = Depends(LimiteParCompte("second_facteur", nombre=10, secondes=600))
DEJA_ACTIF = "Le second code est déjà actif sur ce compte."


async def _compte(session: AsyncSession, principal: Principal) -> Utilisateur:
    utilisateur = await session.get(Utilisateur, principal.id, with_for_update=True)
    if utilisateur is None or not utilisateur.est_actif:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Compte introuvable")
    return utilisateur


async def _mot_de_passe(utilisateur: Utilisateur, mot_de_passe: str) -> None:
    valide = await asyncio.to_thread(
        _mot_de_passe_valide, utilisateur.mot_de_passe_hash, mot_de_passe
    )
    if not valide:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Mot de passe incorrect")


async def _couper_les_sessions(session: AsyncSession, utilisateur: Utilisateur) -> None:
    await session.execute(
        update(JetonRafraichissement)
        .where(
            JetonRafraichissement.utilisateur_id == utilisateur.id,
            JetonRafraichissement.revoque_le.is_(None),
        )
        .values(revoque_le=datetime.now(UTC))
    )


def _tracer(session: AsyncSession, request: Request, utilisateur: Utilisateur, action: str) -> None:
    journaliser(
        session,
        JournalAudit,
        action=action,
        acteur_id=utilisateur.id,
        objet_type="utilisateur",
        objet_id=utilisateur.id,
        adresse_ip=_ip(request),
    )


@routeur.get("", summary="Mon second code de connexion est-il actif ?")
async def etat(
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> EtatSecondFacteur:
    utilisateur = await session.get(Utilisateur, principal.id)
    if utilisateur is None or not utilisateur.est_actif:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Compte introuvable")
    return EtatSecondFacteur(
        actif=utilisateur.second_facteur_actif, actif_le=utilisateur.second_facteur_actif_le
    )


@routeur.post(
    "/preparation",
    summary="Recevoir la clé à mettre dans l'application d'authentification",
    dependencies=[LIMITE],
)
async def preparer(
    donnees: MotDePasseActuel,
    request: Request,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> CleSecondFacteur:
    """Rien ne change à la connexion tant que le premier code n'a pas été vérifié (activation).
    Une nouvelle préparation remplace la clé précédente."""
    utilisateur = await _compte(session, principal)
    if utilisateur.second_facteur_actif:
        raise HTTPException(status.HTTP_409_CONFLICT, DEJA_ACTIF)
    await _mot_de_passe(utilisateur, donnees.mot_de_passe)
    secret = totp.nouveau_secret()
    coffre: Coffre = request.app.state.coffre
    utilisateur.second_facteur_secret = coffre.fermer(secret, utilisateur.id)
    utilisateur.second_facteur_pas = None
    _tracer(session, request, utilisateur, "second_facteur.prepare")
    await session.commit()
    adresse = totp.lien(
        secret,
        afficher_telephone(utilisateur.telephone),
        _parametres(request).second_facteur_emetteur,
    )
    return CleSecondFacteur(cle=totp.cle_lisible(secret), lien=adresse, qr=totp.qr(adresse))


@routeur.post(
    "/activation",
    summary="Activer le second code en saisissant le code affiché par l'application",
    dependencies=[LIMITE],
)
async def activer(
    donnees: ActivationSecondFacteur,
    request: Request,
    response: Response,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> Jetons:
    utilisateur = await _compte(session, principal)
    if utilisateur.second_facteur_actif:
        raise HTTPException(status.HTTP_409_CONFLICT, DEJA_ACTIF)
    if not utilisateur.second_facteur_secret:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Demandez d'abord la clé à mettre dans votre application."
        )
    pas = totp.verifier(secret_du_compte(request, utilisateur), donnees.code, dernier_pas=None)
    if pas is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, CODE_FAUX)
    utilisateur.second_facteur_actif_le = datetime.now(UTC)
    utilisateur.second_facteur_pas = pas
    # Les sessions ouvertes sans second code (autres appareils) sont fermées ; celle-ci repart
    # avec des jetons qui disent le second facteur.
    await _couper_les_sessions(session, utilisateur)
    _tracer(session, request, utilisateur, "second_facteur.active")
    jetons, _ = await _emettre_jetons(
        request, response, session, utilisateur, "navigateur", second_facteur=True
    )
    await session.commit()
    return jetons


@routeur.post(
    "/retrait",
    summary="Retirer le second code (mot de passe et code du moment demandés)",
    dependencies=[LIMITE],
)
async def retirer(
    donnees: RetraitSecondFacteur,
    request: Request,
    response: Response,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> Jetons:
    utilisateur = await _compte(session, principal)
    if not utilisateur.second_facteur_actif:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Aucun second code n'est actif sur ce compte."
        )
    await _mot_de_passe(utilisateur, donnees.mot_de_passe)
    pas = totp.verifier(
        secret_du_compte(request, utilisateur),
        donnees.code,
        dernier_pas=utilisateur.second_facteur_pas,
    )
    if pas is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, CODE_FAUX)
    utilisateur.second_facteur_secret = None
    utilisateur.second_facteur_actif_le = None
    utilisateur.second_facteur_pas = None
    await _couper_les_sessions(session, utilisateur)
    _tracer(session, request, utilisateur, "second_facteur.retire")
    jetons, _ = await _emettre_jetons(request, response, session, utilisateur, "navigateur")
    await session.commit()
    return jetons
