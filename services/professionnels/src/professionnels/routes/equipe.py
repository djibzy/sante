"""L'équipe : vérifier les diplômes (modérateurs), réglages et journal (gestion)."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy import ColumnElement, delete, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import undefer

from professionnels import acces, effectif, horloge, identifiants, prix_bibou
from professionnels.coffre import Coffre, PhotoIllisible
from professionnels.messager import annoncer
from professionnels.models import (
    Annonce,
    Changement,
    JournalAudit,
    MembreEquipe,
    Metier,
    Photo,
    Profil,
    Reglages,
    StatutProfil,
)
from professionnels.routes import GESTION, MODERATION, parametres, tracer
from professionnels.schemas import (
    Antecedent,
    ChangementVue,
    Decision,
    DecisionChangement,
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
    "changement.demande": "Nouveau diplôme envoyé",
    "changement.decide": "Nouveau diplôme décidé",
    "diplome.consulte": "Diplôme consulté",
    "disponibilite.dite": "Dit chercher un poste",
    "disponibilite.retiree": "Ne cherche plus de poste",
    "annonce.deposee": "Offre déposée par un employeur",
    "annonce.mise_en_avant": "Formation mise en avant (payée)",
    "annonce.plus_en_avant": "Formation remise à sa place",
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
    "groupe.enregistre": "Groupe anonyme ouvert ou modifié",
    "groupe.message_equipe": "Message de l'équipe dans un groupe",
    "groupe.message_retire": "Message retiré d'un groupe",
    "groupe.message_garde": "Message signalé dans un groupe, gardé",
    "groupe.exclusion": "Auteur anonyme exclu des groupes",
    "groupe.exclusion_levee": "Exclusion des groupes levée",
    "reglages.modifies": "Réglages modifiés",
    "membre.ajoute": "Rôle donné",
    "membre.retire": "Rôle retiré",
}
PRECISIONS = {
    "valide": "Vérifié",
    "refuse": "Refusé",
    "suspendu": "Suspendu",
    "professionnels:admin": "Gestion",
    "professionnels:moderateur": "Modération",
}
# Un changement en attente se range avec les demandes à vérifier.
EN_CHANGEMENT = select(Changement.profil_id).where(Changement.statut == StatutProfil.EN_ATTENTE)


@routeur.get("/demandes", summary="Les demandes dans un état, les plus anciennes d'abord")
async def lister(
    statut: StatutProfil = StatutProfil.EN_ATTENTE,
    q: Annotated[str, Query(max_length=80)] = "",
    metier: Metier | None = None,
    _: Principal = Depends(MODERATION),
    session: AsyncSession = Depends(session_db),
) -> list[DemandeResume]:
    """`q` : un nom, une ville, un lieu de travail ou un identifiant. 300 lignes au plus."""
    etat: ColumnElement[bool] = Profil.statut == statut
    if statut == StatutProfil.EN_ATTENTE:
        etat = or_(etat, Profil.id.in_(EN_CHANGEMENT))
    requete = select(Profil, Profil.id.in_(EN_CHANGEMENT)).where(etat)
    if metier is not None:
        requete = requete.where(Profil.metier == metier)
    if cherche := q.strip():
        numero = identifiants.lire(cherche)
        champs = (Profil.nom, Profil.ville, Profil.lieu_travail)
        requete = requete.where(
            Profil.numero == numero[1]
            if numero
            else or_(*(c.icontains(cherche, autoescape=True) for c in champs))
        )
    lignes = await session.execute(requete.order_by(Profil.demande_le, Profil.id).limit(300))
    return [
        DemandeResume.model_validate(p).model_copy(update={"changement": change})
        for p, change in lignes.all()
    ]


async def _trouver(session: AsyncSession, identifiant: UUID, *, verrou: bool = False) -> Profil:
    profil = await session.get(Profil, identifiant, with_for_update=verrou)
    if profil is None:
        raise acces.introuvable("Demande")
    return profil


async def changement_de(session: AsyncSession, profil: Profil) -> Changement | None:
    trouve: Changement | None = await session.scalar(
        select(Changement).where(
            Changement.profil_id == profil.id, Changement.statut == StatutProfil.EN_ATTENTE
        )
    )
    return trouve


async def _photos_ouvertes(session: AsyncSession, profil: Profil, moderateur: UUID) -> bool:
    """Cette personne a-t-elle ouvert chaque photo gardée ? Le journal le dit ; une photo renvoyée
    porte un autre identifiant et se regarde de nouveau."""
    photos = set(await session.scalars(select(Photo.id).where(Photo.profil_id == profil.id)))
    lues = await session.scalars(
        select(JournalAudit.details["photo"].astext).where(
            JournalAudit.action == "diplome.consulte",
            JournalAudit.objet_id == str(profil.compte_id),
            JournalAudit.acteur_id == moderateur,
        )
    )
    return bool(photos) and {str(p) for p in photos} <= set(lues)


async def _exiger_photos_ouvertes(
    session: AsyncSession, profil: Profil, principal: Principal
) -> None:
    if not await _photos_ouvertes(session, profil, principal.id):
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Ouvrez d'abord la photo du diplôme, puis validez"
        )


async def _fiche(session: AsyncSession, profil: Profil, principal: Principal) -> DemandeEquipe:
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
    nouveau = await changement_de(session, profil)
    return DemandeEquipe(
        **DemandeResume.model_validate(profil).model_dump(exclude={"changement"}),
        changement=nouveau is not None,
        nouveau=ChangementVue.model_validate(nouveau) if nouveau else None,
        specialite=profil.specialite,
        service=profil.service,
        numero_ordre=profil.numero_ordre,
        motif=profil.motif,
        decide_le=profil.decide_le,
        photos=list(photos),
        photos_ouvertes=await _photos_ouvertes(session, profil, principal.id),
        antecedents=[Antecedent(statut=d.details["statut"], le=d.cree_le) for d in decisions],
    )


@routeur.get("/demandes/{profil_id}", summary="Une demande")
async def fiche(
    profil_id: UUID,
    principal: Principal = Depends(MODERATION),
    session: AsyncSession = Depends(session_db),
) -> DemandeEquipe:
    return await _fiche(session, await _trouver(session, profil_id), principal)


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
    # L'identifiant de la photo, jamais la photo : il dit laquelle a été ouverte.
    tracer(
        session,
        request,
        principal,
        "diplome.consulte",
        "compte",
        profil.compte_id,
        photo=str(photo_id),
    )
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
    if avant == StatutProfil.EN_ATTENTE and decision.statut == StatutProfil.VALIDE:
        await _exiger_photos_ouvertes(session, profil, principal)
    if decision.statut == StatutProfil.SUSPENDU:  # un nouveau diplôme en attente tombe avec
        await session.execute(delete(Changement).where(Changement.profil_id == profil.id))
        profil.disponible_le, profil.disponible_contact = None, ""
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
    if decision.statut == StatutProfil.SUSPENDU:
        await prix_bibou.retirer(parametres(request), [profil.compte_id], principal.id)
    # Le motif ne passe pas par Telegram : il se lit sur le site.
    texte = {
        StatutProfil.VALIDE: "Votre diplôme est vérifié : votre espace professionnel est ouvert.",
        StatutProfil.REFUSE: "Votre demande n'a pas été acceptée. Le motif est dans votre espace.",
        StatutProfil.SUSPENDU: "Votre accès est suspendu. Le motif est dans votre espace.",
    }[decision.statut]
    await _repondre(request, profil, texte)
    return await _fiche(session, profil, principal)


async def _repondre(request: Request, profil: Profil, texte: str) -> None:
    """La réponse sur un diplôme : par Telegram, ou par SMS à qui ne l'a pas relié (si le relais
    est allumé). C'est le seul message de ce service qui parte par SMS."""
    p = parametres(request)
    suite = f"{texte} {p.url_publique}/espace"
    await annoncer(p, [profil.compte_id], suite, sms=f"Yasal Santé Pro : {suite}"[:160])


@routeur.post("/demandes/{profil_id}/changement", summary="Accepter ou refuser un nouveau diplôme")
async def decider_changement(
    profil_id: UUID,
    decision: DecisionChangement,
    request: Request,
    principal: Principal = Depends(MODERATION),
    session: AsyncSession = Depends(session_db),
) -> DemandeEquipe:
    """Accepté, il remplace le métier et le nom de la fiche. Refusé, la fiche ne bouge pas et
    l'accès reste ouvert."""
    profil = await _trouver(session, profil_id, verrou=True)
    if profil.compte_id == principal.id:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Un autre modérateur doit décider de votre demande"
        )
    nouveau = await changement_de(session, profil)
    if nouveau is None:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Cette demande a déjà changé d'état : rechargez la page"
        )
    if decision.accepter:
        await _exiger_photos_ouvertes(session, profil, principal)
        for champ in ("nom", "metier", "specialite", "numero_ordre"):
            setattr(profil, champ, getattr(nouveau, champ))
        await session.delete(nouveau)
        texte = "Votre nouveau diplôme est vérifié : votre fiche est à jour."
    else:
        if not decision.motif:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT, "Dites pourquoi : la personne le lira"
            )
        nouveau.statut, nouveau.motif = StatutProfil.REFUSE, decision.motif
        texte = "Votre nouveau diplôme n'a pas été accepté. Le motif est dans votre espace."
    # Les photos s'effacent un mois après cette décision, comme après la première.
    profil.decide_le, profil.decide_par = horloge.maintenant(), principal.id
    tracer(
        session,
        request,
        principal,
        "changement.decide",
        "compte",
        profil.compte_id,
        statut=StatutProfil.VALIDE if decision.accepter else StatutProfil.REFUSE,
    )
    await session.commit()
    await _repondre(request, profil, texte)
    return await _fiche(session, profil, principal)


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
    if (saisie.depots_ouverts or saisie.employeurs_ouverts) and not (
        saisie.responsable and saisie.contact
    ):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "Avant d'ouvrir, indiquez le responsable des données et son contact",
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
        employeurs_ouverts=saisie.employeurs_ouverts,
    )
    await session.commit()
    return ReglagesVue.model_validate(reglages)


@routeur.get("/journal", summary="Qui a fait quoi, dont chaque lecture d'un diplôme")
async def journal(
    request: Request,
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
    if avant is None:
        await effectif.actualiser(session, parametres(request))
    noms: dict[str, str] = {}
    for modele in (MembreEquipe, Profil):
        for compte, nom in (await session.execute(select(modele.compte_id, modele.nom))).all():
            noms.setdefault(str(compte), nom)

    # Les lignes écrites avant que le journal ne note le titre : il se relit sur l'annonce.
    sans_titre = {
        UUID(ligne.objet_id)
        for ligne in lignes
        if ligne.objet_type == "annonce" and ligne.objet_id and "titre" not in ligne.details
    }
    titres: dict[str, str] = {}
    if sans_titre:
        trouves = await session.execute(
            select(Annonce.id, Annonce.titre).where(Annonce.id.in_(sans_titre))
        )
        titres = {str(identifiant): titre for identifiant, titre in trouves.all()}

    def precision(ligne: JournalAudit) -> str:
        if ligne.objet_type == "annonce":
            return str(ligne.details.get("titre") or titres.get(str(ligne.objet_id), ""))
        cle = str(ligne.details.get("statut") or ligne.details.get("role") or "")
        return PRECISIONS.get(cle, "")

    def qui(identifiant: object) -> str:
        cle = str(identifiant)
        return noms.get(cle, f"compte {cle[-6:]}")

    return [
        LigneJournal(
            id=ligne.id,
            precision=precision(ligne),
            le=ligne.cree_le,
            action=LIBELLES.get(ligne.action, ligne.action),
            acteur=qui(ligne.acteur_id) if ligne.acteur_id else "",
            concerne=qui(ligne.objet_id) if ligne.objet_type == "compte" else "",
        )
        for ligne in lignes
    ]
