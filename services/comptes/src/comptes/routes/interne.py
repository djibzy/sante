"""Routes entre services, jamais appelées par un navigateur.

Caddy ferme `/interne/*` depuis l'extérieur ; les services les appellent sur le réseau interne de
Compose (`http://comptes:8000`), avec la clé partagée `COMPTES_CLE_SERVICES` dans l'en-tête
`X-Cle-Service`. Sans clé réglée, tout est refusé.

Un service ne donne que ses propres rôles d'équipe (ROLES_DELEGUES) : jamais « admin », jamais
ceux d'un autre produit. Le service vérifie lui-même, avant d'appeler, que la personne connectée
en a le droit ; Comptes journalise qui l'a demandé. Seule exception : Professionnels accorde le prix
professionnel de Bibou (`/prix-professionnel`), qui n'ouvre aucun écran d'équipe.
"""

import hmac
from datetime import UTC, datetime, timedelta
from typing import Any, Literal
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import any_, func, literal, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from comptes import groupes, numero
from comptes.models import (
    GroupeTelegram,
    JournalAudit,
    LiaisonTelegram,
    MessageSms,
    MessageTelegram,
    Utilisateur,
)
from comptes.routes.auth import _parametres
from comptes.telegram import ErreurTelegram, client_pour
from socle.audit import journaliser
from socle.db import session_db
from socle.security import ROLE_ADMIN
from socle.telephones import NumeroInvalide, normaliser_telephone

routeur = APIRouter(prefix="/interne/v1", tags=["entre services"], include_in_schema=False)


def service_reconnu(request: Request, x_cle_service: str = Header(default="")) -> None:
    attendue = _parametres(request).cle_services.get_secret_value()
    if not attendue or not hmac.compare_digest(x_cle_service.encode(), attendue.encode()):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Service non reconnu")


class MessagePourCompte(BaseModel):
    compte_id: UUID
    texte: str = Field(min_length=1, max_length=4000)
    bouton: groupes.Bouton | None = None


class EnvoiTelegram(BaseModel):
    source: str = Field(pattern=r"^[a-z]{3,30}$")
    messages: list[MessagePourCompte] = Field(min_length=1, max_length=2000)
    # Un texte court (un SMS), le même pour tous : envoyé par SMS aux comptes non reliés au bot,
    # si le relais est allumé. Jamais d'information de santé ni de nom : un rappel et un lien.
    texte_sms: str | None = Field(default=None, min_length=1, max_length=160)


class BilanEnvoi(BaseModel):
    """Combien de messages partiront par Telegram (comptes reliés), combien non, et combien de
    ces derniers recevront le texte court par SMS."""

    relies: int
    non_relies: int
    par_sms: int = 0


@routeur.post(
    "/telegram/messages",
    summary="Écrire, par le bot Telegram, aux comptes qui y sont reliés",
    dependencies=[Depends(service_reconnu)],
)
async def ecrire(
    envoi: EnvoiTelegram, request: Request, session: AsyncSession = Depends(session_db)
) -> BilanEnvoi:
    """Les messages vont dans la boîte d'envoi ; le service comptes-telegram les remet. Un compte
    non relié est compté, sans plus : la réponse ne dit pas lesquels. Avec `texte_sms` et le
    relais allumé, il reçoit ce texte par SMS, dans la limite de `sms_relais_par_jour`."""
    p = _parametres(request)
    comptes = {m.compte_id for m in envoi.messages}
    relies: set[UUID] = set()
    if p.telegram_actif:
        relies = set(
            await session.scalars(
                select(LiaisonTelegram.utilisateur_id).where(
                    LiaisonTelegram.utilisateur_id.in_(comptes)
                )
            )
        )
    nombre = 0
    for message in envoi.messages:
        if message.compte_id in relies:
            session.add(
                MessageTelegram(
                    utilisateur_id=message.compte_id,
                    source=envoi.source,
                    texte=message.texte,
                    bouton=message.bouton.pour_telegram(envoi.source, p.telegram_bot)
                    if message.bouton
                    else None,
                )
            )
            nombre += 1
    par_sms = 0
    if envoi.texte_sms and p.sms_relais_actif:
        par_sms = await _relayer_par_sms(session, envoi, comptes - relies, p.sms_relais_par_jour)
    await session.commit()
    return BilanEnvoi(relies=nombre, non_relies=len(envoi.messages) - nombre, par_sms=par_sms)


class EnvoiEquipe(BaseModel):
    source: str = Field(pattern=r"^[a-z]{3,30}$")
    role: str = Field(max_length=40)
    texte: str = Field(min_length=1, max_length=4000)


@routeur.post(
    "/telegram/equipe",
    summary="Écrire, par le bot Telegram, à l'équipe du service appelant",
    dependencies=[Depends(service_reconnu)],
)
async def ecrire_a_l_equipe(
    envoi: EnvoiEquipe, request: Request, session: AsyncSession = Depends(session_db)
) -> BilanEnvoi:
    """Les comptes actifs qui ont ce rôle, toujours un rôle du service appelant ; le service
    n'apprend pas lesquels. Personne n'a le rôle : les administrateurs reçoivent le message."""
    if not envoi.role.startswith(f"{envoi.source}:"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Ce rôle n'est pas celui de ce service")
    comptes: list[UUID] = []
    for role in (envoi.role, ROLE_ADMIN):
        comptes = list(
            await session.scalars(
                select(Utilisateur.id).where(
                    Utilisateur.est_actif.is_(True), literal(role) == func.any(Utilisateur.roles)
                )
            )
        )
        if comptes:
            break
    if not comptes:
        return BilanEnvoi(relies=0, non_relies=0)
    messages = [MessagePourCompte(compte_id=c, texte=envoi.texte) for c in comptes]
    return await ecrire(EnvoiTelegram(source=envoi.source, messages=messages), request, session)


async def _relayer_par_sms(
    session: AsyncSession, envoi: EnvoiTelegram, comptes: set[UUID], par_jour: int
) -> int:
    """Met le texte court en boîte d'envoi SMS pour ces comptes : actifs, sous le plafond du jour
    (dernières 24 heures, toutes sources). Une seule fois par compte et par appel."""
    if not comptes or not envoi.texte_sms:
        return 0
    actifs = set(
        await session.scalars(
            select(Utilisateur.id).where(
                Utilisateur.id.in_(comptes), Utilisateur.est_actif.is_(True)
            )
        )
    )
    depuis = datetime.now(UTC) - timedelta(days=1)
    lignes = await session.execute(
        select(MessageSms.utilisateur_id, func.count())
        .where(MessageSms.utilisateur_id.in_(actifs), MessageSms.cree_le >= depuis)
        .group_by(MessageSms.utilisateur_id)
    )
    deja: dict[UUID, int] = {compte: nombre for compte, nombre in lignes.all()}
    nombre = 0
    for compte in sorted(actifs):
        if deja.get(compte, 0) >= par_jour:
            continue
        session.add(MessageSms(utilisateur_id=compte, source=envoi.source, texte=envoi.texte_sms))
        nombre += 1
    return nombre


class BotVu(BaseModel):
    """Vide si le bot n'est pas réglé. `ajout` se complète avec un code de liaison."""

    nom: str
    droits: str


@routeur.get("/telegram/bot", summary="Le nom du bot", dependencies=[Depends(service_reconnu)])
async def le_bot(request: Request) -> BotVu:
    p = _parametres(request)
    return BotVu(nom=p.telegram_bot if p.telegram_actif else "", droits=groupes.DROITS)


async def _dans_le_groupe(
    request: Request, session: AsyncSession, groupe_id: UUID, source: str, faire: Any
) -> Any:
    """Le groupe de ce service, et le bot. 409 : Telegram refuse (droit manquant, bot sorti du
    groupe) ; la phrase de Telegram ne contient jamais le jeton."""
    p = _parametres(request)
    groupe = await session.get(GroupeTelegram, groupe_id)
    if groupe is None or groupe.source != source or not p.telegram_actif:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Groupe introuvable")
    try:
        if (bot := getattr(request.app.state, "telegram", None)) is not None:
            return await faire(bot, groupe)
        async with httpx.AsyncClient(timeout=20) as client:
            return await faire(client_pour(p, client), groupe)
    except ErreurTelegram as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc


@routeur.get(
    "/telegram/groupes/{groupe_id}",
    summary="Ce que le bot peut faire dans ce groupe",
    dependencies=[Depends(service_reconnu)],
)
async def lire_groupe(
    groupe_id: UUID, source: str, request: Request, session: AsyncSession = Depends(session_db)
) -> groupes.EtatGroupe:
    async def faire(bot: Any, groupe: GroupeTelegram) -> groupes.EtatGroupe:
        return await groupes.etat(bot, _parametres(request), groupe)

    resultat: groupes.EtatGroupe = await _dans_le_groupe(request, session, groupe_id, source, faire)
    return resultat


@routeur.post(
    "/telegram/groupes/{groupe_id}/actions",
    summary="Écrire dans un groupe, ouvrir ou fermer la parole, faire sortir",
    dependencies=[Depends(service_reconnu)],
)
async def agir_dans_groupe(
    groupe_id: UUID,
    demande: groupes.ActionGroupe,
    request: Request,
    session: AsyncSession = Depends(session_db),
) -> groupes.BilanAction:
    async def faire(bot: Any, groupe: GroupeTelegram) -> groupes.BilanAction:
        return await groupes.agir(session, bot, _parametres(request).telegram_bot, groupe, demande)

    resultat: groupes.BilanAction = await _dans_le_groupe(
        request, session, groupe_id, demande.source, faire
    )
    return resultat


# Rôles qu'un service peut donner depuis son propre espace d'équipe.
ROLES_DELEGUES: dict[str, frozenset[str]] = {
    "boutique": frozenset({"boutique:admin", "boutique:atelier", "boutique:partenaire"}),
    "formation": frozenset({"formation:admin", "formation:relecteur"}),
    "professionnels": frozenset({"professionnels:admin", "professionnels:moderateur"}),
    "annuaire": frozenset({"annuaire:admin", "annuaire:verificateur"}),
    "prestations": frozenset({"prestations:admin", "prestations:terrain"}),
}
# Le prix professionnel de Bibou suit un diplôme vérifié : Professionnels l'accorde à une personne
# qui l'a demandé, et le retire. C'est un prix, pas un accès d'équipe.
ROLE_PRIX_PRO = "boutique:pro"
SANS_COMPTE = (
    "Aucun compte à ce numéro : la personne crée d'abord son compte (« Créer mon compte »), "
    "puis vous l'ajoutez"
)


NUMERO_NON_CONFIRME = (
    "Cette personne n'a pas encore confirmé son numéro : elle le fait dans « Mon compte », puis "
    "vous l'ajoutez"
)


class ChangementRole(BaseModel):
    source: str = Field(pattern=r"^[a-z]{3,30}$")
    telephone: str = Field(min_length=6, max_length=30)
    role: str = Field(max_length=40)
    retirer: bool = False
    demande_par: UUID = Field(description="Compte de la personne qui a fait le changement")


class CompteEquipe(BaseModel):
    compte_id: UUID
    nom: str
    telephone: str
    roles: list[str]
    numero_verifie: bool = False


@routeur.post(
    "/roles",
    summary="Donner ou retirer un rôle d'équipe du service appelant",
    dependencies=[Depends(service_reconnu)],
)
async def changer_role(
    demande: ChangementRole, request: Request, session: AsyncSession = Depends(session_db)
) -> CompteEquipe:
    if demande.role not in ROLES_DELEGUES.get(demande.source, frozenset()):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Ce rôle ne se donne pas depuis ce service")
    try:
        telephone = normaliser_telephone(demande.telephone, _parametres(request).region_telephone)
    except NumeroInvalide as exc:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Numéro de téléphone invalide"
        ) from exc
    utilisateur = await session.scalar(
        select(Utilisateur).where(Utilisateur.telephone == telephone).with_for_update()
    )
    if demande.retirer and (utilisateur is None or demande.role not in utilisateur.roles):
        # Le service garde parfois le numéro d'avant : on retrouve la personne qui l'a quitté.
        utilisateur = await numero.ancien_titulaire(session, telephone, demande.role) or utilisateur
    if utilisateur is None or not utilisateur.est_actif:
        raise HTTPException(status.HTTP_404_NOT_FOUND, SANS_COMPTE)
    if (
        _parametres(request).numero_exige
        and not demande.retirer
        and not utilisateur.telephone_verifie
    ):
        raise HTTPException(status.HTTP_409_CONFLICT, NUMERO_NON_CONFIRME)
    avait = demande.role in utilisateur.roles
    autres = [r for r in utilisateur.roles if r != demande.role]
    utilisateur.roles = autres if demande.retirer else [*autres, demande.role]
    if avait == demande.retirer:  # vraiment changé : tracé
        journaliser(
            session,
            JournalAudit,
            action="utilisateur.role_retire" if demande.retirer else "utilisateur.role_attribue",
            acteur_id=demande.demande_par,
            objet_type="utilisateur",
            objet_id=utilisateur.id,
            details={"role": demande.role, "par": demande.source},
        )
    await session.commit()
    return CompteEquipe(
        compte_id=utilisateur.id,
        nom=utilisateur.nom,
        telephone=utilisateur.telephone,
        roles=list(utilisateur.roles),
        numero_verifie=utilisateur.telephone_verifie,
    )


@routeur.get(
    "/roles",
    summary="Les comptes qui portent les rôles d'équipe du service appelant",
    dependencies=[Depends(service_reconnu)],
)
async def lister_roles(
    source: str, session: AsyncSession = Depends(session_db)
) -> list[CompteEquipe]:
    """Y compris les personnes nommées par une commande du serveur. Seulement les rôles de ce
    service : ni « admin », ni ceux d'un autre produit."""
    delegues = ROLES_DELEGUES.get(source, frozenset())
    if not delegues:
        return []
    comptes = await session.scalars(
        select(Utilisateur)
        .where(
            or_(*(literal(role) == any_(Utilisateur.roles) for role in sorted(delegues))),
            Utilisateur.est_actif.is_(True),
        )
        .order_by(Utilisateur.id)
    )
    return [
        CompteEquipe(
            compte_id=c.id,
            nom=c.nom,
            telephone=c.telephone,
            roles=[r for r in c.roles if r in delegues],
            numero_verifie=c.telephone_verifie,
        )
        for c in comptes
    ]


class PrixProfessionnel(BaseModel):
    source: Literal["professionnels"]
    comptes: list[UUID] = Field(min_length=1, max_length=2000)
    accorder: bool
    demande_par: UUID | None = Field(default=None, description="Vide : fait par le service seul")


@routeur.post(
    "/prix-professionnel",
    summary="Accorder ou retirer le prix professionnel de Bibou, selon le diplôme vérifié",
    dependencies=[Depends(service_reconnu)],
)
async def changer_prix_professionnel(
    demande: PrixProfessionnel, session: AsyncSession = Depends(session_db)
) -> dict[str, int]:
    """Combien de comptes ont vraiment changé. Un compte absent ou fermé est ignoré."""
    comptes = await session.scalars(
        select(Utilisateur)
        .where(Utilisateur.id.in_(demande.comptes), Utilisateur.est_actif.is_(True))
        .order_by(Utilisateur.id)
        .with_for_update()
    )
    changes = 0
    for compte in comptes:
        if (ROLE_PRIX_PRO in compte.roles) == demande.accorder:
            continue
        autres = [role for role in compte.roles if role != ROLE_PRIX_PRO]
        compte.roles = [*autres, ROLE_PRIX_PRO] if demande.accorder else autres
        journaliser(
            session,
            JournalAudit,
            action="utilisateur.role_attribue" if demande.accorder else "utilisateur.role_retire",
            acteur_id=demande.demande_par,
            objet_type="utilisateur",
            objet_id=compte.id,
            details={"role": ROLE_PRIX_PRO, "par": demande.source},
        )
        changes += 1
    await session.commit()
    return {"changes": changes}
