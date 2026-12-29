"""Le professionnel : demander la vérification de son diplôme, tenir sa fiche, ses données."""

import asyncio
from typing import Annotated, Any

import httpx
from fastapi import APIRouter, Depends, Form, HTTPException, Request, UploadFile, status
from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from professionnels import acces, effectif, horloge, prix_bibou
from professionnels.anonymat import Sceau
from professionnels.coffre import Coffre
from professionnels.models import (
    Annonce,
    Changement,
    Favori,
    JournalAudit,
    Message,
    MessageGroupe,
    Photo,
    Profil,
    RoleMembre,
    SignalementGroupe,
    StatutAnnonce,
    StatutProfil,
    TypeAnnonce,
)
from professionnels.photos import PhotoRefusee, nettoyer
from professionnels.routes import parametres
from professionnels.routes.annonces import repondre_encore
from professionnels.schemas import (
    NOTICE_VERSION,
    AnnonceVue,
    ChangementVue,
    MonEspace,
    Notice,
    ProfilVue,
    SaisieChangement,
    SaisieDemande,
    SaisieDisponibilite,
    SaisieLieu,
)
from socle.audit import journaliser
from socle.db import session_db
from socle.ids import uuid7
from socle.limites import LimiteParCompte
from socle.security import Principal, principal_requis

routeur = APIRouter(prefix="/api/v1", tags=["professionnel"])
ENVOIS = LimiteParCompte("demande", 10, 3600)


def _refus(message: str) -> HTTPException:
    return HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, message)


@routeur.get("/notice", summary="Qui tient les données, et si les demandes sont ouvertes")
async def notice(request: Request, session: AsyncSession = Depends(session_db)) -> Notice:
    reglages = await acces.reglages(session)
    p = parametres(request)
    offres = await session.scalar(
        select(func.count()).where(
            Annonce.type == TypeAnnonce.EMPLOI,
            Annonce.statut == StatutAnnonce.PUBLIEE,
            repondre_encore(),
        )
    )
    return Notice(
        responsable=reglages.responsable,
        contact=reglages.contact,
        depots_ouverts=reglages.depots_ouverts,
        photos_jours=p.photos_jours_apres_decision,
        refus_jours=p.refus_jours,
        disponible_jours=p.disponible_jours,
        inscrits_jours=p.inscrits_jours_apres_formation,
        employeurs_ouverts=reglages.employeurs_ouverts,
        offres_en_cours=offres or 0,
    )


@routeur.get("/moi", summary="Ma fiche et l'état de ma demande")
async def moi(
    principal: Principal = Depends(principal_requis), session: AsyncSession = Depends(session_db)
) -> MonEspace:
    profil = await acces.profil_du_compte(session, principal.id)
    reglages = await acces.reglages(session)
    verifie = profil is not None and profil.statut == StatutProfil.VALIDE
    changement = await _changement(session, profil)
    return MonEspace(
        profil=ProfilVue.model_validate(profil) if profil else None,
        changement=ChangementVue.model_validate(changement) if changement else None,
        depots_ouverts=reglages.depots_ouverts,
        lien_telegram=reglages.lien_telegram if verifie else "",
    )


async def _changement(session: AsyncSession, profil: Profil | None) -> Changement | None:
    if profil is None:
        return None
    trouve: Changement | None = await session.scalar(
        select(Changement).where(Changement.profil_id == profil.id)
    )
    return trouve


async def _verifier_envoi(session: AsyncSession, accepte_notice: bool) -> None:
    if not (await acces.reglages(session)).depots_ouverts:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Les demandes ne sont pas encore ouvertes : revenez bientôt"
        )
    if not accepte_notice:
        raise _refus("Lisez et acceptez la notice pour envoyer votre demande")


async def _remplacer_photos(
    request: Request, session: AsyncSession, profil: Profil, propres: list[bytes]
) -> None:
    await session.execute(delete(Photo).where(Photo.profil_id == profil.id))
    coffre: Coffre = request.app.state.coffre
    for contenu in propres:
        identifiant = uuid7()
        session.add(
            Photo(id=identifiant, profil_id=profil.id, contenu=coffre.fermer(contenu, identifiant))
        )


async def _prevenir_moderateurs(request: Request, session: AsyncSession) -> None:
    p = parametres(request)
    texte = f"Un diplôme est à vérifier. {p.url_publique}/equipe"
    await effectif.prevenir(session, p, RoleMembre.MODERATION, texte)


async def _photos_propres(request: Request, photos: list[UploadFile]) -> list[bytes]:
    p = parametres(request)
    if not 1 <= len(photos) <= p.photos_max:
        raise _refus(f"Joignez de 1 à {p.photos_max} photos de votre diplôme")
    propres = []
    for photo in photos:
        contenu = await photo.read(p.photo_octets_max + 1)
        if len(contenu) > p.photo_octets_max:
            raise HTTPException(
                status.HTTP_413_CONTENT_TOO_LARGE,
                f"Photo trop lourde : {p.photo_octets_max // 1_000_000} Mo au plus",
            )
        try:
            propres.append(await asyncio.to_thread(nettoyer, contenu))
        except PhotoRefusee as exc:
            raise _refus(str(exc)) from exc
    return propres


@routeur.post(
    "/demande",
    status_code=status.HTTP_201_CREATED,
    summary="Demander la vérification de mon diplôme (de nouveau après un refus)",
    dependencies=[Depends(ENVOIS)],
)
async def demander(
    request: Request,
    donnees: Annotated[str, Form(description="La fiche, en JSON (SaisieDemande)")],
    photos: list[UploadFile],
    accepte_notice: Annotated[bool, Form()] = False,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> ProfilVue:
    await _verifier_envoi(session, accepte_notice)
    try:
        saisie = SaisieDemande.model_validate_json(donnees)
    except ValueError as exc:
        raise _refus("Vérifiez les champs du formulaire") from exc
    profil = await session.scalar(
        select(Profil).where(Profil.compte_id == principal.id).with_for_update()
    )
    if profil and profil.statut == StatutProfil.VALIDE:
        raise HTTPException(status.HTTP_409_CONFLICT, "Votre diplôme est déjà vérifié")
    if profil and profil.statut == StatutProfil.SUSPENDU:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Votre accès est suspendu : écrivez à l'équipe"
        )
    propres = await _photos_propres(request, photos)
    instant = horloge.maintenant()
    if profil is None:
        profil = Profil(compte_id=principal.id)
        session.add(profil)
    for champ, valeur in saisie.model_dump().items():
        setattr(profil, champ, valeur)
    profil.nom = principal.nom[:120]
    profil.statut = StatutProfil.EN_ATTENTE
    profil.motif = ""
    profil.demande_le = profil.notice_acceptee_le = instant
    profil.notice_version = NOTICE_VERSION
    profil.decide_le = profil.decide_par = None
    await session.flush()
    await _remplacer_photos(request, session, profil, propres)
    journaliser(
        session,
        JournalAudit,
        action="demande.envoyee",
        acteur_id=principal.id,
        objet_type="compte",
        objet_id=principal.id,
    )
    await session.commit()
    await _prevenir_moderateurs(request, session)
    return ProfilVue.model_validate(profil)


@routeur.post(
    "/moi/changement",
    status_code=status.HTTP_201_CREATED,
    summary="Envoyer un nouveau diplôme : autre métier, autre nom",
    dependencies=[Depends(ENVOIS)],
)
async def changer(
    request: Request,
    donnees: Annotated[str, Form(description="Le nouveau diplôme, en JSON (SaisieChangement)")],
    photos: list[UploadFile],
    accepte_notice: Annotated[bool, Form()] = False,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> ChangementVue:
    """L'espace reste ouvert avec l'ancienne fiche jusqu'à la décision d'un modérateur."""
    await _verifier_envoi(session, accepte_notice)
    try:
        saisie = SaisieChangement.model_validate_json(donnees)
    except ValueError as exc:
        raise _refus("Vérifiez les champs du formulaire") from exc
    propres = await _photos_propres(request, photos)
    profil = await session.scalar(
        select(Profil).where(Profil.compte_id == principal.id).with_for_update()
    )
    if profil is None or profil.statut != StatutProfil.VALIDE:
        raise HTTPException(status.HTTP_409_CONFLICT, "Faites d'abord vérifier un premier diplôme")
    instant = horloge.maintenant()
    changement = await _changement(session, profil)
    if changement is None:
        changement = Changement(profil_id=profil.id)
        session.add(changement)
    for champ, valeur in saisie.model_dump().items():
        setattr(changement, champ, valeur)
    changement.statut, changement.motif = StatutProfil.EN_ATTENTE, ""
    changement.demande_le = profil.notice_acceptee_le = instant
    profil.notice_version = NOTICE_VERSION
    await session.flush()
    await _remplacer_photos(request, session, profil, propres)
    journaliser(
        session,
        JournalAudit,
        action="changement.demande",
        acteur_id=principal.id,
        objet_type="compte",
        objet_id=principal.id,
    )
    await session.commit()
    await _prevenir_moderateurs(request, session)
    return ChangementVue.model_validate(changement)


@routeur.put("/moi/disponibilite", summary="Dire que je cherche un poste, ou ne plus le dire")
async def dire_disponible(
    saisie: SaisieDisponibilite,
    profil: Profil = Depends(acces.professionnel_verifie),
    session: AsyncSession = Depends(session_db),
) -> ProfilVue:
    if saisie.disponible and not saisie.contact:
        raise _refus("Indiquez le numéro où l'équipe peut vous appeler")
    profil.disponible_le = horloge.maintenant() if saisie.disponible else None
    profil.disponible_contact = saisie.contact if saisie.disponible else ""
    journaliser(
        session,
        JournalAudit,
        action="disponibilite.dite" if saisie.disponible else "disponibilite.retiree",
        acteur_id=profil.compte_id,
        objet_type="compte",
        objet_id=profil.compte_id,
    )
    await session.commit()
    return ProfilVue.model_validate(profil)


@routeur.patch("/moi", summary="Changer mon lieu de travail et mes alertes")
async def modifier(
    saisie: SaisieLieu,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> ProfilVue:
    profil = await acces.profil_du_compte(session, principal.id)
    if profil is None:
        raise acces.introuvable("Fiche")
    for champ, valeur in saisie.model_dump().items():
        setattr(profil, champ, valeur)
    await session.commit()
    return ProfilVue.model_validate(profil)


@routeur.post(
    "/moi/prix-professionnel",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Demander le prix professionnel chez Bibou",
)
async def demander_prix_professionnel(
    request: Request,
    profil: Profil = Depends(acces.professionnel_verifie),
    session: AsyncSession = Depends(session_db),
) -> None:
    """Bibou saura seulement que ce compte a droit au prix : ni le métier, ni le diplôme."""
    # La fiche reste verrouillée jusqu'au bout : une suspension au même instant passe après.
    compte_id = profil.compte_id
    statut = await session.scalar(
        select(Profil.statut).where(Profil.id == profil.id).with_for_update()
    )
    if statut != StatutProfil.VALIDE:
        raise HTTPException(status.HTTP_409_CONFLICT, "Votre fiche a changé : rechargez la page")
    try:
        await prix_bibou.changer(
            parametres(request), [compte_id], accorder=True, demande_par=compte_id
        )
    except httpx.HTTPError as exc:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "Le service des comptes ne répond pas : réessayez"
        ) from exc
    journaliser(
        session,
        JournalAudit,
        action="prix_bibou.demande",
        acteur_id=compte_id,
        objet_type="compte",
        objet_id=compte_id,
    )
    await session.commit()


@routeur.get("/moi/donnees", summary="Télécharger mes données")
async def mes_donnees(
    request: Request,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    """Y compris chaque date où un modérateur a ouvert une photo du diplôme."""
    profil = await acces.profil_du_compte(session, principal.id)
    deposees = [
        AnnonceVue.model_validate(a).model_dump(mode="json")
        for a in await session.scalars(
            select(Annonce).where(Annonce.depose_par == principal.id).order_by(Annonce.cree_le)
        )
    ]
    if profil is None:
        return {"fiche": None, "offres_deposees": deposees}
    changement = await _changement(session, profil)
    gardees = await session.scalars(
        select(Annonce.titre)
        .join(Favori, Favori.annonce_id == Annonce.id)
        .where(Favori.profil_id == profil.id)
        .order_by(Favori.cree_le)
    )
    photos = await session.scalars(select(Photo.id).where(Photo.profil_id == profil.id))
    lectures = await session.scalars(
        select(JournalAudit.cree_le)
        .where(
            JournalAudit.action == "diplome.consulte",
            JournalAudit.objet_id == str(principal.id),
            JournalAudit.cree_le >= profil.cree_le,
        )
        .order_by(JournalAudit.cree_le)
    )
    messages = await session.scalars(
        select(Message).where(Message.auteur_id == profil.id).order_by(Message.cree_le)
    )
    sceau: Sceau = request.app.state.sceau
    anonymes = await session.scalars(
        select(MessageGroupe)
        .where(MessageGroupe.empreinte == sceau.empreinte(principal.id))
        .order_by(MessageGroupe.cree_le)
    )
    annonces = await session.scalars(
        select(Annonce).where(Annonce.auteur_id == profil.id).order_by(Annonce.cree_le)
    )
    return {
        "fiche": ProfilVue.model_validate(profil).model_dump(mode="json"),
        "nouveau_diplome": ChangementVue.model_validate(changement).model_dump(mode="json")
        if changement
        else None,
        "notice": {
            "version": profil.notice_version,
            "acceptee_le": profil.notice_acceptee_le.isoformat(),
        },
        "photos_du_diplome_gardees": len(photos.all()),
        "diplome_consulte_le": [instant.isoformat() for instant in lectures],
        "messages": [
            {"sujet": m.sujet, "texte": m.texte, "le": m.cree_le.isoformat()} for m in messages
        ],
        "messages_des_groupes_anonymes": [
            {"sujet": m.sujet, "texte": m.texte, "le": m.cree_le.isoformat()} for m in anonymes
        ],
        "annonces_proposees": [
            AnnonceVue.model_validate(a).model_dump(mode="json") for a in annonces
        ],
        "annonces_gardees": list(gardees),
        "offres_deposees": deposees,
    }


@routeur.delete(
    "/moi/donnees", status_code=status.HTTP_204_NO_CONTENT, summary="Effacer mes données"
)
async def effacer(
    request: Request,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> None:
    """Fiche, photos et messages. Dans un groupe anonyme, le texte et l'empreinte partent ; les
    réponses des autres restent. Une annonce publiée reste, sans son nom : elle appartient à la
    structure qui recrute. Le journal garde qu'un effacement a eu lieu."""
    efface = await session.execute(
        delete(Profil).where(Profil.compte_id == principal.id).returning(Profil.statut)
    )
    statut = efface.scalar()
    sceau: Sceau = request.app.state.sceau
    empreinte = sceau.empreinte(principal.id)
    await session.execute(
        delete(SignalementGroupe).where(
            SignalementGroupe.message_id.in_(
                select(MessageGroupe.id).where(MessageGroupe.empreinte == empreinte)
            )
            | (SignalementGroupe.empreinte == empreinte)
        )
    )
    await session.execute(
        update(MessageGroupe)
        .where(MessageGroupe.empreinte == empreinte)
        .values(
            empreinte="",
            texte="",
            sujet="",
            metier="",
            masque=False,
            retire_le=func.coalesce(MessageGroupe.retire_le, horloge.maintenant()),
        )
    )
    deposees = await session.execute(
        update(Annonce)
        .where(Annonce.depose_par == principal.id)
        .values(depose_par=None, depose_par_nom="")
        .returning(Annonce.id)
    )
    if statut is not None or deposees.all():
        journaliser(
            session,
            JournalAudit,
            action="profil.efface",
            acteur_id=principal.id,
            objet_type="compte",
            objet_id=principal.id,
        )
    await session.commit()
    if statut in (StatutProfil.VALIDE, StatutProfil.SUSPENDU):  # plus de diplôme vérifié
        await prix_bibou.retirer(parametres(request), [principal.id], principal.id)
