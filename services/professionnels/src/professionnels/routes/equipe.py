"""L'équipe : vérifier les diplômes (modérateurs), réglages et journal (gestion)."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import undefer

from professionnels import acces, horloge, prix_bibou
from professionnels.coffre import Coffre, PhotoIllisible
from professionnels.messager import annoncer
from professionnels.models import (
    JournalAudit,
    MembreEquipe,
    Photo,
    Profil,
    Reglages,
    StatutProfil,
)
from professionnels.routes import GESTION, MODERATION, parametres, tracer
from professionnels.schemas import (
    Antecedent,
    Decision,
    DemandeEquipe,
    DemandeResume,
    LigneJournal,
    ReglagesVue,
)
from socle.db import session_db
from socle.security import Principal

routeur = APIRouter(prefix="/api/v1/equipe", tags=["équipe"])

# D'un état à l'autre : ce qu'un modérateur peut décider.
SUITES = {
    StatutProfil.EN_ATTENTE: {StatutProfil.VALIDE, StatutProfil.REFUSE},
    StatutProfil.REFUSE: set(),  # la personne renvoie une demande
    StatutProfil.VALIDE: {StatutProfil.SUSPENDU},
    StatutProfil.SUSPENDU: {StatutProfil.VALIDE},
}
LIBELLES = {
    "demande.envoyee": "Demande envoyée",
    "demande.decidee": "Demande décidée",
    "diplome.consulte": "Diplôme consulté",
    "prix_bibou.demande": "Prix professionnel demandé chez Bibou",
    "profil.efface": "Données effacées par la personne",
    "annonce.publiee": "Annonce publiée",
    "annonce.corrigee": "Annonce corrigée",
    "annonce.refusee": "Annonce refusée",
    "annonce.retiree": "Annonce retirée",
    "annonce.pourvue": "Annonce pourvue",
    "message.equipe": "Message écrit au nom de l'équipe",
    "message.retire": "Message retiré du canal",
    "message.garde": "Message signalé, gardé",
    "reglages.modifies": "Réglages modifiés",
    "membre.ajoute": "Rôle donné",
    "membre.retire": "Rôle retiré",
}


@routeur.get("/demandes", summary="Les demandes dans un état, les plus anciennes d'abord")
async def lister(
    statut: StatutProfil = StatutProfil.EN_ATTENTE,
    _: Principal = Depends(MODERATION),
    session: AsyncSession = Depends(session_db),
) -> list[DemandeResume]:
    lignes = await session.scalars(
        select(Profil).where(Profil.statut == statut).order_by(Profil.demande_le, Profil.id)
    )
    return [DemandeResume.model_validate(p) for p in lignes]


async def _trouver(session: AsyncSession, identifiant: UUID, *, verrou: bool = False) -> Profil:
    profil = await session.get(Profil, identifiant, with_for_update=verrou)
    if profil is None:
        raise acces.introuvable("Demande")
    return profil


async def _fiche(session: AsyncSession, profil: Profil) -> DemandeEquipe:
    """Avec les décisions passées sur ce compte, même s'il a effacé ses données depuis."""
    photos = await session.scalars(
        select(Photo.id).where(Photo.profil_id == profil.id).order_by(Photo.id)
    )
    decisions = await session.scalars(
        select(JournalAudit)
        .where(
            JournalAudit.action == "demande.decidee",
            JournalAudit.objet_id == str(profil.compte_id),
        )
        .order_by(JournalAudit.cree_le)
    )
    return DemandeEquipe(
        **DemandeResume.model_validate(profil).model_dump(),
        specialite=profil.specialite,
        service=profil.service,
        numero_ordre=profil.numero_ordre,
        motif=profil.motif,
        decide_le=profil.decide_le,
        photos=list(photos),
        antecedents=[Antecedent(statut=d.details["statut"], le=d.cree_le) for d in decisions],
    )


@routeur.get("/demandes/{profil_id}", summary="Une demande")
async def fiche(
    profil_id: UUID,
    _: Principal = Depends(MODERATION),
    session: AsyncSession = Depends(session_db),
) -> DemandeEquipe:
    return await _fiche(session, await _trouver(session, profil_id))


@routeur.get("/demandes/{profil_id}/photos/{photo_id}", summary="Voir une photo du diplôme")
async def photo(
    profil_id: UUID,
    photo_id: UUID,
    request: Request,
    principal: Principal = Depends(MODERATION),
    session: AsyncSession = Depends(session_db),
) -> Response:
    """Chaque lecture est écrite au journal avant que la photo ne parte. Aucune adresse publique :
    il faut la session d'un modérateur."""
    profil = await _trouver(session, profil_id)
    trouvee = await session.scalar(
        select(Photo)
        .options(undefer(Photo.contenu))
        .where(Photo.id == photo_id, Photo.profil_id == profil_id)
    )
    if trouvee is None:
        raise acces.introuvable("Photo")
    coffre: Coffre = request.app.state.coffre
    try:
        contenu = coffre.ouvrir(trouvee.contenu, trouvee.id)
    except PhotoIllisible as exc:
        raise HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            "Cette photo ne se lit plus : demandez à la personne de la renvoyer",
        ) from exc
    tracer(session, request, principal, "diplome.consulte", "compte", profil.compte_id)
    await session.commit()
    return Response(contenu, media_type="image/jpeg", headers={"Cache-Control": "no-store"})


@routeur.post("/demandes/{profil_id}/decision", summary="Valider, refuser, suspendre, rétablir")
async def decider(
    profil_id: UUID,
    decision: Decision,
    request: Request,
    principal: Principal = Depends(MODERATION),
    session: AsyncSession = Depends(session_db),
) -> DemandeEquipe:
    profil = await _trouver(session, profil_id, verrou=True)
    if profil.compte_id == principal.id:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Un autre modérateur doit décider de votre demande"
        )
    avant = StatutProfil(profil.statut)
    if decision.statut not in SUITES[avant]:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Cette demande a déjà changé d'état : rechargez la page"
        )
    if decision.statut != StatutProfil.VALIDE and not decision.motif:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Dites pourquoi : la personne le lira"
        )
    profil.statut = decision.statut
    profil.motif = "" if decision.statut == StatutProfil.VALIDE else decision.motif
    profil.decide_le = horloge.maintenant()
    profil.decide_par = principal.id
    tracer(
        session,
        request,
        principal,
        "demande.decidee",
        "compte",
        profil.compte_id,
        statut=decision.statut,
    )
    await session.commit()
    p = parametres(request)
    if decision.statut == StatutProfil.SUSPENDU:
        await prix_bibou.retirer(p, [profil.compte_id], principal.id)
    # Le motif ne passe pas par Telegram : il se lit sur le site.
    texte = {
        StatutProfil.VALIDE: "Votre diplôme est vérifié : votre espace professionnel est ouvert.",
        StatutProfil.REFUSE: "Votre demande n'a pas été acceptée. Le motif est dans votre espace.",
        StatutProfil.SUSPENDU: "Votre accès est suspendu. Le motif est dans votre espace.",
    }[decision.statut]
    await annoncer(p, [profil.compte_id], f"{texte} {p.url_publique}/espace")
    return await _fiche(session, profil)


@routeur.get("/reglages", summary="Réglages de l'espace")
async def lire_reglages(
    _: Principal = Depends(GESTION), session: AsyncSession = Depends(session_db)
) -> ReglagesVue:
    return ReglagesVue.model_validate(await acces.reglages(session))


@routeur.put("/reglages", summary="Changer les réglages")
async def regler(
    saisie: ReglagesVue,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> ReglagesVue:
    if saisie.depots_ouverts and not (saisie.responsable and saisie.contact):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "Avant d'ouvrir les demandes, indiquez le responsable des données et son contact",
        )
    reglages = await session.get(Reglages, 1, with_for_update=True)
    if reglages is None:
        reglages = Reglages(id=1)
        session.add(reglages)
    for champ, valeur in saisie.model_dump().items():
        setattr(reglages, champ, valeur)
    tracer(
        session,
        request,
        principal,
        "reglages.modifies",
        "reglages",
        1,
        depots_ouverts=saisie.depots_ouverts,
    )
    await session.commit()
    return ReglagesVue.model_validate(reglages)


@routeur.get("/journal", summary="Qui a fait quoi, dont chaque lecture d'un diplôme")
async def journal(
    avant: UUID | None = None,
    action: str | None = None,
    _: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> list[LigneJournal]:
    requete = select(JournalAudit).order_by(JournalAudit.id.desc()).limit(200)
    if avant is not None:
        requete = requete.where(JournalAudit.id < avant)
    if action is not None:
        requete = requete.where(JournalAudit.action == action)
    lignes = list(await session.scalars(requete))
    noms: dict[str, str] = {}
    for modele in (MembreEquipe, Profil):
        for compte, nom in (await session.execute(select(modele.compte_id, modele.nom))).all():
            noms.setdefault(str(compte), nom)

    def qui(identifiant: object) -> str:
        cle = str(identifiant)
        return noms.get(cle, f"compte {cle[-6:]}")

    return [
        LigneJournal(
            le=ligne.cree_le,
            action=LIBELLES.get(ligne.action, ligne.action),
            acteur=qui(ligne.acteur_id) if ligne.acteur_id else "",
            concerne=qui(ligne.objet_id) if ligne.objet_type == "compte" else "",
        )
        for ligne in lignes
    ]
