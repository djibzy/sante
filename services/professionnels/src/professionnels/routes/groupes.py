"""Les groupes d'entraide anonymes : des professionnels vérifiés s'y parlent sans se nommer. Ni les
membres ni les modérateurs ne voient qui écrit ; un message se signale, se retire, et son auteur
s'exclut sans être nommé. Aucun patient, même sans son nom.

Rien ici ne relie un compte à un message : pas de ligne au journal, pas d'alerte Telegram au membre,
et la limite d'envoi se compte sur l'empreinte (professionnels.anonymat)."""

from collections.abc import Iterable
from datetime import timedelta
from typing import Annotated, NamedTuple
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import delete, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from professionnels import acces, effectif, horloge
from professionnels.anonymat import Sceau, indice
from professionnels.models import (
    ExclusionGroupe,
    Groupe,
    MessageGroupe,
    MotifSignalement,
    Profil,
    RoleMembre,
    SignalementGroupe,
    StatutGroupe,
    StatutProfil,
)
from professionnels.routes import MODERATION, parametres, tracer
from professionnels.schemas import (
    DiscussionGroupeVue,
    ExclusionVue,
    GroupeVue,
    MesGroupes,
    MessageGroupeVue,
    SaisieEquipeGroupe,
    SaisieExclusion,
    SaisieGroupe,
    SaisieGroupeEquipe,
    SaisieMessageGroupe,
    SaisieSignalement,
    SignaleGroupeVue,
)
from socle.db import session_db
from socle.ids import uuid7
from socle.limites import _Limite
from socle.security import Principal

routeur = APIRouter(prefix="/api/v1", tags=["groupes anonymes"])
PAR_PAGE = 30
# « Sage-femme » désigne quelqu'un quand il n'y en a que deux.
MEMBRES_PAR_METIER = 5
SIGNALEMENTS_AVANT_MASQUE = 3
Recherche = Annotated[str, Query(max_length=80)]


def _refus(message: str) -> HTTPException:
    return HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, message)


def _sceau(request: Request) -> Sceau:
    valeur: Sceau = request.app.state.sceau
    return valeur


class Auteur(NamedTuple):
    """La personne qui lit ou écrit. Son profil ne va jamais dans une ligne de message."""

    empreinte: str
    metier: str


async def membre(request: Request, profil: Profil = Depends(acces.professionnel_verifie)) -> Auteur:
    return Auteur(_sceau(request).empreinte(profil.compte_id), profil.metier)


class LimiteAnonyme(_Limite):
    """Comme LimiteParCompte, sans écrire le compte : une ligne « ce compte, à cette seconde » à
    côté d'un message de la même seconde nommerait son auteur."""

    origine = "ce compte"

    async def __call__(self, request: Request, auteur: Auteur = Depends(membre)) -> None:
        await self._compter(request, f"anonyme:{auteur.empreinte}")


ENVOIS = LimiteAnonyme("groupe_message", 30, 3600)
SIGNALEMENTS = LimiteAnonyme("groupe_signalement", 20, 3600)
PROPOSITIONS = LimiteAnonyme("groupe_propose", 3, 86400)


# --- Lire ---------------------------------------------------------------------------------------


def _vue(message: MessageGroupe, auteur: Auteur | None) -> MessageGroupeVue:
    le_mien = auteur is not None and message.empreinte == auteur.empreinte
    cache = message.masque and auteur is not None and not le_mien
    return MessageGroupeVue(
        id=message.id,
        rang=message.rang,
        equipe=message.equipe,
        metier=message.metier,
        texte="" if cache else message.texte,
        retire=message.retire_le is not None,
        masque=message.masque,
        le_mien=le_mien,
        cree_le=message.cree_le,
    )


async def _discussions(
    session: AsyncSession,
    groupe_id: UUID,
    auteur: Auteur | None,
    avant: UUID | None,
    q: str,
    miennes: bool = False,
) -> list[DiscussionGroupeVue]:
    requete = (
        select(MessageGroupe)
        .where(MessageGroupe.groupe_id == groupe_id, MessageGroupe.reponse_a.is_(None))
        .order_by(MessageGroupe.dernier_id.desc())
        .limit(PAR_PAGE)
    )
    racine = func.coalesce(MessageGroupe.reponse_a, MessageGroupe.id)
    if avant is not None:
        requete = requete.where(MessageGroupe.dernier_id < avant)
    if cherche := q.strip():
        trouves = select(racine).where(
            MessageGroupe.groupe_id == groupe_id,
            or_(
                MessageGroupe.texte.icontains(cherche, autoescape=True),
                MessageGroupe.sujet.icontains(cherche, autoescape=True),
            ),
        )
        if auteur is not None:  # un message masqué ne se devine pas mot à mot
            trouves = trouves.where(MessageGroupe.masque.is_(False))
        requete = requete.where(MessageGroupe.id.in_(trouves))
    if miennes and auteur is not None:
        requete = requete.where(
            MessageGroupe.id.in_(select(racine).where(MessageGroupe.empreinte == auteur.empreinte))
        )
    racines = list(await session.scalars(requete))
    reponses: dict[UUID, list[MessageGroupeVue]] = {m.id: [] for m in racines}
    lignes = await session.scalars(
        select(MessageGroupe)
        .where(MessageGroupe.reponse_a.in_(reponses))
        .order_by(MessageGroupe.id)
    )
    for ligne in lignes:
        if ligne.reponse_a is not None:
            reponses[ligne.reponse_a].append(_vue(ligne, auteur))
    vues = []
    for m in racines:
        vue = _vue(m, auteur)
        cache = m.masque and auteur is not None and not vue.le_mien
        vues.append(
            DiscussionGroupeVue(
                **vue.model_dump(),
                sujet="" if cache else m.sujet,
                dernier_id=m.dernier_id,
                reponses=reponses[m.id],
            )
        )
    return vues


async def _groupes(session: AsyncSession, statuts: Iterable[StatutGroupe]) -> list[GroupeVue]:
    nombre = (
        select(func.count())
        .where(MessageGroupe.groupe_id == Groupe.id, MessageGroupe.reponse_a.is_(None))
        .correlate(Groupe)
        .scalar_subquery()
    )
    lignes = await session.execute(
        select(Groupe, nombre).where(Groupe.statut.in_(list(statuts))).order_by(Groupe.nom)
    )
    vues = []
    for groupe, discussions in lignes:
        vue = GroupeVue.model_validate(groupe)
        vue.discussions = discussions
        vues.append(vue)
    return vues


async def _groupe(session: AsyncSession, identifiant: UUID, *statuts: StatutGroupe) -> Groupe:
    groupe = await session.get(Groupe, identifiant)
    if groupe is None or (statuts and groupe.statut not in statuts):
        raise acces.introuvable("Groupe")
    return groupe


async def _exclusion(session: AsyncSession, empreinte: str) -> ExclusionGroupe | None:
    trouvee: ExclusionGroupe | None = await session.scalar(
        select(ExclusionGroupe).where(
            ExclusionGroupe.empreinte == empreinte,
            or_(
                ExclusionGroupe.jusqu_au.is_(None),
                ExclusionGroupe.jusqu_au > horloge.maintenant(),
            ),
        )
    )
    return trouvee


async def _verifies(session: AsyncSession, metier: str | None = None) -> int:
    requete = select(func.count()).where(Profil.statut == StatutProfil.VALIDE)
    if metier is not None:
        requete = requete.where(Profil.metier == metier)
    return await session.scalar(requete) or 0


@routeur.get("/groupes", summary="Les groupes, et ce que j'y peux")
async def lister(
    request: Request,
    auteur: Auteur = Depends(membre),
    session: AsyncSession = Depends(session_db),
) -> MesGroupes:
    exclusion = await _exclusion(session, auteur.empreinte)
    return MesGroupes(
        groupes=await _groupes(session, (StatutGroupe.OUVERT, StatutGroupe.FERME)),
        membres=await _verifies(session),
        exclu=exclusion is not None,
        exclu_jusqu_au=exclusion.jusqu_au if exclusion else None,
        exclu_motif=exclusion.motif if exclusion else "",
        metier_montrable=await _verifies(session, auteur.metier) >= MEMBRES_PAR_METIER,
        mois_gardes=parametres(request).groupes_mois,
    )


@routeur.get("/groupes/{groupe_id}/discussions", summary="Les discussions d'un groupe")
async def lire(
    groupe_id: UUID,
    avant: UUID | None = None,
    q: Recherche = "",
    miennes: bool = False,
    auteur: Auteur = Depends(membre),
    session: AsyncSession = Depends(session_db),
) -> list[DiscussionGroupeVue]:
    await _groupe(session, groupe_id, StatutGroupe.OUVERT, StatutGroupe.FERME)
    return await _discussions(session, groupe_id, auteur, avant, q, miennes)


# --- Écrire -------------------------------------------------------------------------------------


async def _exiger_non_exclu(session: AsyncSession, auteur: Auteur) -> None:
    exclusion = await _exclusion(session, auteur.empreinte)
    if exclusion is not None:
        fin = f" jusqu'au {exclusion.jusqu_au:%d/%m/%Y}" if exclusion.jusqu_au else ""
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, f"Vous ne pouvez plus écrire dans les groupes{fin}"
        )


def _exiger_sans_personne(*textes: str) -> None:
    for texte in textes:
        if trouve := indice(texte):
            raise _refus(
                f"Ce message contient {trouve}. Retirez tout ce qui peut faire reconnaître "
                "quelqu'un, puis renvoyez-le."
            )


async def _ecrire(
    session: AsyncSession,
    groupe: Groupe,
    saisie: SaisieEquipeGroupe,
    auteur: Auteur | None,
    metier: str = "",
) -> MessageGroupe:
    identifiant = uuid7()
    message = MessageGroupe(
        id=identifiant,
        dernier_id=identifiant,
        groupe_id=groupe.id,
        empreinte=auteur.empreinte if auteur else "",
        equipe=auteur is None,
        rang=1 if auteur else 0,
        metier=metier,
        sujet=saisie.sujet,
        texte=saisie.texte,
    )
    if saisie.reponse_a is None:
        if not saisie.sujet:
            raise _refus("Donnez un sujet à la discussion")
    else:
        # Verrouillée : deux réponses simultanées ne prennent pas le même numéro.
        racine = await session.scalar(
            select(MessageGroupe)
            .where(
                MessageGroupe.id == saisie.reponse_a,
                MessageGroupe.groupe_id == groupe.id,
                MessageGroupe.reponse_a.is_(None),
            )
            .with_for_update()
        )
        if racine is None:
            raise acces.introuvable("Discussion")
        racine.dernier_id = identifiant
        message.reponse_a, message.sujet = racine.id, ""
        if auteur is not None:
            message.rang = await _rang(session, racine.id, auteur)
    session.add(message)
    await session.flush()
    return message


async def _rang(session: AsyncSession, racine: UUID, auteur: Auteur) -> int:
    dans = or_(MessageGroupe.id == racine, MessageGroupe.reponse_a == racine)
    mien = await session.scalar(
        select(MessageGroupe.rang).where(dans, MessageGroupe.empreinte == auteur.empreinte).limit(1)
    )
    if mien is not None:
        return mien
    # Le 1 reste à qui a ouvert la discussion, même si c'est l'équipe.
    return max(await session.scalar(select(func.max(MessageGroupe.rang)).where(dans)) or 1, 1) + 1


async def _trouver(session: AsyncSession, identifiant: UUID) -> MessageGroupe:
    message = await session.scalar(
        select(MessageGroupe)
        .where(MessageGroupe.id == identifiant, MessageGroupe.retire_le.is_(None))
        .with_for_update()
    )
    if message is None:
        raise acces.introuvable("Message")
    return message


async def _oublier_signalements(session: AsyncSession, message: MessageGroupe) -> None:
    await session.execute(
        delete(SignalementGroupe).where(SignalementGroupe.message_id == message.id)
    )
    message.masque = False


async def _retirer(session: AsyncSession, message: MessageGroupe) -> None:
    await _oublier_signalements(session, message)
    message.texte = message.sujet = message.metier = ""
    message.retire_le = horloge.maintenant()


@routeur.post(
    "/groupes",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Proposer un groupe aux modérateurs, sans dire qui",
    dependencies=[Depends(PROPOSITIONS)],
)
async def proposer(
    saisie: SaisieGroupe,
    request: Request,
    auteur: Auteur = Depends(membre),
    session: AsyncSession = Depends(session_db),
) -> None:
    await _exiger_non_exclu(session, auteur)
    _exiger_sans_personne(saisie.nom, saisie.description)
    session.add(Groupe(**saisie.model_dump(), statut=StatutGroupe.PROPOSE))
    await session.commit()
    p = parametres(request)
    texte = f"Un groupe anonyme est proposé, à relire. {p.url_publique}/equipe/groupes"
    await effectif.prevenir(session, p, RoleMembre.MODERATION, texte)


@routeur.post(
    "/groupes/{groupe_id}/messages",
    status_code=status.HTTP_201_CREATED,
    summary="Ouvrir une discussion, ou répondre, sans son nom",
    dependencies=[Depends(ENVOIS)],
)
async def ecrire(
    groupe_id: UUID,
    saisie: SaisieMessageGroupe,
    auteur: Auteur = Depends(membre),
    session: AsyncSession = Depends(session_db),
) -> MessageGroupeVue:
    groupe = await _groupe(session, groupe_id, StatutGroupe.OUVERT)
    await _exiger_non_exclu(session, auteur)
    _exiger_sans_personne(saisie.sujet, saisie.texte)
    metier = ""
    if saisie.montrer_metier:
        if await _verifies(session, auteur.metier) < MEMBRES_PAR_METIER:
            raise _refus("Trop peu de membres font votre métier : le montrer vous désignerait")
        metier = auteur.metier
    message = await _ecrire(session, groupe, saisie, auteur, metier)
    await session.commit()
    return _vue(message, auteur)


@routeur.delete(
    "/groupes/messages/{message_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Retirer mon message",
)
async def retirer_le_mien(
    message_id: UUID,
    auteur: Auteur = Depends(membre),
    session: AsyncSession = Depends(session_db),
) -> None:
    message = await _trouver(session, message_id)
    if message.empreinte != auteur.empreinte:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Ce message n'est pas le vôtre")
    await _retirer(session, message)
    await session.commit()


@routeur.post(
    "/groupes/messages/{message_id}/signalement",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Signaler un message aux modérateurs",
    dependencies=[Depends(SIGNALEMENTS)],
)
async def signaler(
    message_id: UUID,
    saisie: SaisieSignalement,
    request: Request,
    auteur: Auteur = Depends(membre),
    session: AsyncSession = Depends(session_db),
) -> None:
    """« Il parle d'un patient » le masque tout de suite ; un autre motif, au troisième
    signalement."""
    message = await _trouver(session, message_id)
    compte = select(func.count()).where(SignalementGroupe.message_id == message.id)
    deja = await session.scalar(compte)
    await session.execute(
        insert(SignalementGroupe)
        .values(id=uuid7(), message_id=message.id, empreinte=auteur.empreinte, motif=saisie.motif)
        .on_conflict_do_update(
            constraint="uq_signalements_groupes_message", set_={"motif": saisie.motif}
        )
    )
    nombre = await session.scalar(compte)
    if saisie.motif == MotifSignalement.PATIENT or (nombre or 0) >= SIGNALEMENTS_AVANT_MASQUE:
        message.masque = True
    await session.commit()
    if not deja:  # rien du message dans Telegram
        p = parametres(request)
        texte = f"Un message d'un groupe anonyme est signalé : à lire. {p.url_publique}"
        await effectif.prevenir(session, p, RoleMembre.MODERATION, f"{texte}/equipe/groupes")


# --- Modérer ------------------------------------------------------------------------------------


@routeur.get("/equipe/groupes", summary="Tous les groupes, dont ceux proposés")
async def lister_equipe(
    _: Principal = Depends(MODERATION), session: AsyncSession = Depends(session_db)
) -> list[GroupeVue]:
    return await _groupes(session, (StatutGroupe.PROPOSE, StatutGroupe.OUVERT, StatutGroupe.FERME))


@routeur.post("/equipe/groupes", status_code=status.HTTP_201_CREATED, summary="Ouvrir un groupe")
async def ouvrir(
    saisie: SaisieGroupeEquipe,
    request: Request,
    principal: Principal = Depends(MODERATION),
    session: AsyncSession = Depends(session_db),
) -> GroupeVue:
    groupe = Groupe(**saisie.model_dump())
    session.add(groupe)
    await session.flush()
    tracer(session, request, principal, "groupe.enregistre", "groupe", groupe.id, nom=groupe.nom)
    await session.commit()
    return GroupeVue.model_validate(groupe)


@routeur.put("/equipe/groupes/{groupe_id}", summary="Accepter, refuser, renommer ou fermer")
async def modifier(
    groupe_id: UUID,
    saisie: SaisieGroupeEquipe,
    request: Request,
    principal: Principal = Depends(MODERATION),
    session: AsyncSession = Depends(session_db),
) -> GroupeVue:
    groupe = await _groupe(session, groupe_id)
    for champ, valeur in saisie.model_dump().items():
        setattr(groupe, champ, valeur)
    tracer(session, request, principal, "groupe.enregistre", "groupe", groupe.id, nom=groupe.nom)
    await session.commit()
    return GroupeVue.model_validate(groupe)


@routeur.get("/equipe/groupes/signales", summary="Les messages signalés")
async def signales(
    _: Principal = Depends(MODERATION), session: AsyncSession = Depends(session_db)
) -> list[SignaleGroupeVue]:
    lignes = await session.execute(
        select(MessageGroupe, Groupe.nom)
        .join(Groupe, Groupe.id == MessageGroupe.groupe_id)
        .options(selectinload(MessageGroupe.signalements))
        .where(MessageGroupe.id.in_(select(SignalementGroupe.message_id)))
        .order_by(MessageGroupe.id)
        .limit(100)
    )
    vues = []
    for message, nom in lignes:
        vue = _vue(message, None).model_dump()
        if message.sujet:
            vue["texte"] = f"{message.sujet}\n{message.texte}"
        motifs = sorted(s.motif for s in message.signalements)
        vues.append(SignaleGroupeVue(**vue, groupe=nom, motifs=motifs))
    return vues


@routeur.get("/equipe/groupes/exclusions", summary="Les exclusions en cours, sans les noms")
async def exclusions(
    _: Principal = Depends(MODERATION), session: AsyncSession = Depends(session_db)
) -> list[ExclusionVue]:
    lignes = await session.scalars(
        select(ExclusionGroupe)
        .where(
            or_(
                ExclusionGroupe.jusqu_au.is_(None),
                ExclusionGroupe.jusqu_au > horloge.maintenant(),
            )
        )
        .order_by(ExclusionGroupe.cree_le.desc())
    )
    return [ExclusionVue.model_validate(e) for e in lignes]


@routeur.delete(
    "/equipe/groupes/exclusions/{exclusion_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Lever une exclusion",
)
async def lever(
    exclusion_id: UUID,
    request: Request,
    principal: Principal = Depends(MODERATION),
    session: AsyncSession = Depends(session_db),
) -> None:
    exclusion = await session.get(ExclusionGroupe, exclusion_id)
    if exclusion is None:
        raise acces.introuvable("Exclusion")
    if exclusion.empreinte == _sceau(request).empreinte(principal.id):
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Un autre modérateur doit décider de cette exclusion"
        )
    await session.delete(exclusion)
    tracer(session, request, principal, "groupe.exclusion_levee", "exclusion", exclusion_id)
    await session.commit()


@routeur.get("/equipe/groupes/{groupe_id}/discussions", summary="Un groupe, vu par l'équipe")
async def lire_equipe(
    groupe_id: UUID,
    avant: UUID | None = None,
    q: Recherche = "",
    _: Principal = Depends(MODERATION),
    session: AsyncSession = Depends(session_db),
) -> list[DiscussionGroupeVue]:
    await _groupe(session, groupe_id)
    return await _discussions(session, groupe_id, None, avant, q)


@routeur.post(
    "/equipe/groupes/{groupe_id}/messages",
    status_code=status.HTTP_201_CREATED,
    summary="Écrire au nom de l'équipe",
)
async def ecrire_equipe(
    groupe_id: UUID,
    saisie: SaisieEquipeGroupe,
    request: Request,
    principal: Principal = Depends(MODERATION),
    session: AsyncSession = Depends(session_db),
) -> MessageGroupeVue:
    groupe = await _groupe(session, groupe_id, StatutGroupe.OUVERT)
    message = await _ecrire(session, groupe, saisie, None)
    tracer(session, request, principal, "groupe.message_equipe", "message", message.id)
    await session.commit()
    return _vue(message, None)


@routeur.delete(
    "/equipe/groupes/messages/{message_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Retirer un message",
)
async def retirer(
    message_id: UUID,
    request: Request,
    principal: Principal = Depends(MODERATION),
    session: AsyncSession = Depends(session_db),
) -> None:
    message = await _trouver(session, message_id)
    await _retirer(session, message)
    tracer(session, request, principal, "groupe.message_retire", "message", message.id)
    await session.commit()


@routeur.post(
    "/equipe/groupes/messages/{message_id}/garde",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Garder un message signalé, et le montrer de nouveau",
)
async def garder(
    message_id: UUID,
    request: Request,
    principal: Principal = Depends(MODERATION),
    session: AsyncSession = Depends(session_db),
) -> None:
    message = await _trouver(session, message_id)
    if message.empreinte == _sceau(request).empreinte(principal.id):
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Un autre modérateur doit décider de ce message"
        )
    await _oublier_signalements(session, message)
    tracer(session, request, principal, "groupe.message_garde", "message", message.id)
    await session.commit()


@routeur.post(
    "/equipe/groupes/messages/{message_id}/exclusion",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Retirer le message et exclure son auteur, sans savoir qui",
)
async def exclure(
    message_id: UUID,
    saisie: SaisieExclusion,
    request: Request,
    principal: Principal = Depends(MODERATION),
    session: AsyncSession = Depends(session_db),
) -> None:
    """Rien ne dit au modérateur qui il a exclu ; la personne le lit dans les groupes."""
    message = await _trouver(session, message_id)
    if not message.empreinte:
        raise HTTPException(status.HTTP_409_CONFLICT, "Ce message vient de l'équipe")
    jusqu_au = horloge.maintenant() + timedelta(days=saisie.jours) if saisie.jours else None
    valeurs = {"motif": saisie.motif, "jusqu_au": jusqu_au}
    exclusion_id = await session.scalar(
        insert(ExclusionGroupe)
        .values(id=uuid7(), empreinte=message.empreinte, **valeurs)
        .on_conflict_do_update(index_elements=["empreinte"], set_=valeurs)
        .returning(ExclusionGroupe.id)
    )
    await _retirer(session, message)
    tracer(session, request, principal, "groupe.exclusion", "exclusion", exclusion_id)
    await session.commit()
