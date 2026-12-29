"""Offres d'emploi et formations continues : lues par les professionnels vérifiés, proposées par
eux ou par un employeur (professionnels.routes.employeurs), publiées par la gestion."""

from datetime import date
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import ColumnElement, delete, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from professionnels import acces, effectif, horloge
from professionnels.accords import ACCORDS, GENRE
from professionnels.messager import annoncer
from professionnels.models import (
    Annonce,
    Favori,
    Inscrit,
    Profil,
    RoleMembre,
    StatutAnnonce,
    StatutProfil,
    TypeAnnonce,
)
from professionnels.routes import GESTION, parametres, tracer
from professionnels.schemas import (
    AnnonceEquipe,
    AnnonceVue,
    InscritVue,
    Refus,
    SaisieAnnonce,
    SaisieMiseEnAvant,
)
from socle.db import session_db
from socle.limites import LimiteParCompte
from socle.security import Principal, principal_requis

routeur = APIRouter(prefix="/api/v1", tags=["annonces"])
PROPOSITIONS = LimiteParCompte("annonce", 10, 86_400)


# Ce qui n'existe que pour une formation, remis à vide pour un emploi.
SANS_FORMATION: dict[str, Any] = {
    "cout_fcfa": None,
    "publique": False,
    "theme": "",
    "ville": "",
    "en_ligne": False,
    "fin_le": None,
    "lien": "",
    "inscriptions_ouvertes": True,
    "inscription_ici": False,
}


def _defaut(saisie: SaisieAnnonce, limite_connue: date | None) -> str:
    """Ce qui manque ou se contredit, dit à la personne ; vide si tout va bien. Une date limite
    passée se garde quand on corrige autre chose (une formation en cours, par exemple)."""
    ouverte = saisie.type == TypeAnnonce.EMPLOI or saisie.inscriptions_ouvertes
    if ouverte and saisie.date_limite is None:
        return "Indiquez le dernier jour pour répondre"
    passee = saisie.date_limite and saisie.date_limite < horloge.maintenant().date()
    if passee and saisie.date_limite != limite_connue:
        return "La date limite est déjà passée"
    if saisie.type == TypeAnnonce.EMPLOI:
        return ""
    if saisie.fin_le and (saisie.debut_le is None or saisie.fin_le < saisie.debut_le):
        return "La formation doit finir après avoir commencé : vérifiez les deux dates"
    if saisie.publique:
        if not saisie.theme:
            return "Choisissez un thème : le catalogue public s'en sert pour ranger la formation"
        if not (saisie.ville or saisie.en_ligne):
            return "Indiquez la ville, ou cochez « en ligne »"
        if saisie.inscriptions_ouvertes and saisie.debut_le is None:
            return "Indiquez le début : sans lui, le catalogue ne sait pas quand la dire en cours"
    return ""


def verifier(saisie: SaisieAnnonce, limite_connue: date | None = None) -> None:
    if defaut := _defaut(saisie, limite_connue):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, defaut)


def champs(saisie: SaisieAnnonce) -> dict[str, Any]:
    """Une offre d'emploi n'a pas de coût ni de thème, une formation pas de contrat."""
    valeurs = saisie.model_dump()
    valeurs |= SANS_FORMATION if saisie.type == TypeAnnonce.EMPLOI else {"contrat": ""}
    return valeurs


def repondre_encore() -> ColumnElement[bool]:
    return or_(Annonce.date_limite.is_(None), Annonce.date_limite >= horloge.maintenant().date())


@routeur.get("/annonces", summary="Annonces en cours, celles de mon métier d'abord")
async def lister(
    type: TypeAnnonce,
    profil: Profil = Depends(acces.professionnel_verifie),
    session: AsyncSession = Depends(session_db),
) -> list[AnnonceVue]:
    lignes = await session.scalars(
        select(Annonce)
        .where(
            Annonce.type == type,
            Annonce.statut == StatutAnnonce.PUBLIEE,
            repondre_encore(),
        )
        .order_by(
            or_(Annonce.metiers == [], Annonce.metiers.contains([profil.metier])).desc(),
            Annonce.publiee_le.desc(),
        )
        .limit(200)
    )
    gardees = set(
        await session.scalars(select(Favori.annonce_id).where(Favori.profil_id == profil.id))
    )
    return [
        AnnonceVue.model_validate(a).model_copy(update={"gardee": a.id in gardees}) for a in lignes
    ]


@routeur.get("/annonces/gardees", summary="Les annonces que j'ai gardées de côté")
async def mes_gardees(
    profil: Profil = Depends(acces.professionnel_verifie),
    session: AsyncSession = Depends(session_db),
) -> list[AnnonceVue]:
    """Pourvue ou passée, elle reste dans la liste avec son état. Retirée par la gestion, non."""
    lignes = await session.scalars(
        select(Annonce)
        .join(Favori, Favori.annonce_id == Annonce.id)
        .where(
            Favori.profil_id == profil.id,
            Annonce.statut.in_([StatutAnnonce.PUBLIEE, StatutAnnonce.POURVUE]),
        )
        .order_by(Favori.cree_le.desc())
    )
    return [AnnonceVue.model_validate(a).model_copy(update={"gardee": True}) for a in lignes]


@routeur.put(
    "/annonces/{annonce_id}/garde",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Garder une annonce de côté",
)
async def garder(
    annonce_id: UUID,
    profil: Profil = Depends(acces.professionnel_verifie),
    session: AsyncSession = Depends(session_db),
) -> None:
    visible = await session.scalar(
        select(Annonce.id).where(Annonce.id == annonce_id, Annonce.statut == StatutAnnonce.PUBLIEE)
    )
    if visible is None:
        raise acces.introuvable("Annonce")
    await session.execute(
        insert(Favori).values(profil_id=profil.id, annonce_id=annonce_id).on_conflict_do_nothing()
    )
    await session.commit()


@routeur.delete(
    "/annonces/{annonce_id}/garde",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Ne plus la garder",
)
async def ne_plus_garder(
    annonce_id: UUID,
    profil: Profil = Depends(acces.professionnel_verifie),
    session: AsyncSession = Depends(session_db),
) -> None:
    await session.execute(
        delete(Favori).where(Favori.profil_id == profil.id, Favori.annonce_id == annonce_id)
    )
    await session.commit()


@routeur.get("/annonces/miennes", summary="Les annonces que j'ai proposées")
async def miennes(
    profil: Profil = Depends(acces.professionnel_verifie),
    session: AsyncSession = Depends(session_db),
) -> list[AnnonceVue]:
    lignes = await session.scalars(
        select(Annonce).where(Annonce.auteur_id == profil.id).order_by(Annonce.cree_le.desc())
    )
    return await avec_inscrits(session, [AnnonceVue.model_validate(a) for a in lignes])


@routeur.post(
    "/annonces",
    status_code=status.HTTP_201_CREATED,
    summary="Proposer une annonce à l'équipe",
    dependencies=[Depends(PROPOSITIONS)],
)
async def proposer(
    saisie: SaisieAnnonce,
    request: Request,
    profil: Profil = Depends(acces.professionnel_verifie),
    session: AsyncSession = Depends(session_db),
) -> AnnonceVue:
    verifier(saisie)
    annonce = Annonce(**champs(saisie), statut=StatutAnnonce.PROPOSEE, auteur_id=profil.id)
    session.add(annonce)
    await session.commit()
    await demander_relecture(request, session, annonce)
    return AnnonceVue.model_validate(annonce)


@routeur.put(
    "/annonces/{annonce_id}",
    summary="Corriger mon annonce et la renvoyer à l'équipe",
    dependencies=[Depends(PROPOSITIONS)],
)
async def renvoyer(
    annonce_id: UUID,
    saisie: SaisieAnnonce,
    request: Request,
    profil: Profil = Depends(acces.professionnel_verifie),
    session: AsyncSession = Depends(session_db),
) -> AnnonceVue:
    annonce = await trouver(session, annonce_id)
    if annonce.auteur_id != profil.id:
        raise acces.introuvable("Annonce")
    await reprendre(request, session, annonce, saisie)
    return AnnonceVue.model_validate(annonce)


@routeur.get("/annonces/{annonce_id}/inscrits", summary="Les personnes inscrites à ma formation")
async def mes_inscrits(
    annonce_id: UUID,
    profil: Profil = Depends(acces.professionnel_verifie),
    session: AsyncSession = Depends(session_db),
) -> list[InscritVue]:
    annonce = await session.get(Annonce, annonce_id)
    if annonce is None or annonce.auteur_id != profil.id:
        raise acces.introuvable("Annonce")
    return await _inscrits(session, annonce_id)


@routeur.post("/annonces/{annonce_id}/pourvue", summary="Mon annonce a trouvé : la retirer")
async def pourvue(
    annonce_id: UUID,
    request: Request,
    principal: Principal = Depends(principal_requis),
    profil: Profil = Depends(acces.professionnel_verifie),
    session: AsyncSession = Depends(session_db),
) -> AnnonceVue:
    annonce = await trouver(session, annonce_id)
    if annonce.auteur_id != profil.id:
        raise acces.introuvable("Annonce")
    await pourvoir(session, request, principal, annonce)
    return AnnonceVue.model_validate(annonce)


# --- Partagé avec les employeurs et la gestion --------------------------------------------------


async def avec_inscrits[V: AnnonceVue](session: AsyncSession, vues: list[V]) -> list[V]:
    lignes = await session.execute(
        select(Inscrit.annonce_id, func.count())
        .where(Inscrit.annonce_id.in_([v.id for v in vues]))
        .group_by(Inscrit.annonce_id)
    )
    nombres = {annonce: nombre for annonce, nombre in lignes.all()}
    return [v.model_copy(update={"inscrits": nombres.get(v.id, 0)}) for v in vues]


async def _inscrits(session: AsyncSession, annonce_id: UUID) -> list[InscritVue]:
    lignes = await session.scalars(
        select(Inscrit).where(Inscrit.annonce_id == annonce_id).order_by(Inscrit.id)
    )
    return [InscritVue.model_validate(i) for i in lignes]


async def demander_relecture(request: Request, session: AsyncSession, annonce: Annonce) -> None:
    p = parametres(request)
    genre = "offre d'emploi" if annonce.type == TypeAnnonce.EMPLOI else "formation"
    texte = f"Une {genre} est à relire : {annonce.titre}. {p.url_publique}/equipe/annonces"
    await effectif.prevenir(session, p, RoleMembre.GESTION, texte)


async def reprendre(
    request: Request, session: AsyncSession, annonce: Annonce, saisie: SaisieAnnonce
) -> None:
    """Son auteur la corrige, après un refus ou avant la relecture : elle repasse par l'équipe."""
    if annonce.statut not in (StatutAnnonce.REFUSEE, StatutAnnonce.PROPOSEE):
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Cette annonce a été traitée : écrivez à l'équipe"
        )
    if saisie.type != annonce.type:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Le type d'une annonce ne change pas"
        )
    verifier(saisie)
    refusee = annonce.statut == StatutAnnonce.REFUSEE
    for champ, valeur in champs(saisie).items():
        setattr(annonce, champ, valeur)
    annonce.statut = StatutAnnonce.PROPOSEE
    annonce.motif = ""
    await session.commit()
    if refusee:  # sinon la gestion est déjà prévenue
        await demander_relecture(request, session, annonce)


async def _prevenir_auteur(request: Request, annonce: Annonce, suite: str) -> None:
    """Le motif ne passe pas par Telegram : il se lit sur le site."""
    compte = annonce.auteur.compte_id if annonce.auteur else annonce.depose_par
    if compte is None:
        return
    p = parametres(request)
    page = "proposer" if annonce.auteur else "employeurs"
    texte = f"Votre annonce « {annonce.titre} » {suite} {p.url_publique}/{page}"
    await annoncer(p, [compte], texte)


# --- La gestion ---------------------------------------------------------------------------------


def _vue_equipe(annonce: Annonce) -> AnnonceEquipe:
    return AnnonceEquipe(
        **AnnonceVue.model_validate(annonce).model_dump(),
        auteur=annonce.auteur.nom if annonce.auteur else annonce.depose_par_nom,
        employeur=annonce.auteur is None and bool(annonce.depose_par_nom),
    )


async def trouver(session: AsyncSession, identifiant: UUID) -> Annonce:
    annonce = await session.scalar(
        select(Annonce)
        .options(selectinload(Annonce.auteur))
        .where(Annonce.id == identifiant)
        .with_for_update(of=Annonce)
    )
    if annonce is None:
        raise acces.introuvable("Annonce")
    return annonce


async def pourvoir(
    session: AsyncSession, request: Request, principal: Principal, annonce: Annonce
) -> None:
    if annonce.statut != StatutAnnonce.PUBLIEE:
        raise HTTPException(status.HTTP_409_CONFLICT, "Cette annonce n'est pas en ligne")
    annonce.statut = StatutAnnonce.POURVUE
    tracer(
        session, request, principal, "annonce.pourvue", "annonce", annonce.id, titre=annonce.titre
    )
    await session.commit()


async def comptes_vises(session: AsyncSession, annonce: Annonce) -> list[UUID]:
    """Les professionnels vérifiés du métier visé qui ont demandé ces alertes, sauf l'auteur."""
    emploi = annonce.type == TypeAnnonce.EMPLOI
    conditions = [
        Profil.statut == StatutProfil.VALIDE,
        Profil.alertes_emploi if emploi else Profil.alertes_formation,
    ]
    if annonce.metiers:
        conditions.append(Profil.metier.in_(annonce.metiers))
    if annonce.auteur_id:
        conditions.append(Profil.id != annonce.auteur_id)
    return list(await session.scalars(select(Profil.compte_id).where(*conditions)))


async def _prevenir(request: Request, session: AsyncSession, annonce: Annonce) -> None:
    comptes = await comptes_vises(session, annonce)
    emploi = annonce.type == TypeAnnonce.EMPLOI
    genre = "Nouvelle offre d'emploi" if emploi else "Nouvelle formation"
    p = parametres(request)
    texte = f"{genre} : {annonce.titre}, {annonce.lieu}. {p.url_publique}/annonces"
    await annoncer(p, comptes, f"{texte}?type={annonce.type}")


@routeur.get("/equipe/annonces", summary="Toutes les annonces, les propositions d'abord")
async def toutes(
    q: Annotated[str, Query(max_length=80)] = "",
    type: TypeAnnonce | None = None,
    statut: StatutAnnonce | None = None,
    _: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> list[AnnonceEquipe]:
    """`q` : dans le titre, la structure, le lieu ou la ville."""
    conditions: list[ColumnElement[bool]] = []
    if cherche := q.strip():
        colonnes = (Annonce.titre, Annonce.structure, Annonce.lieu, Annonce.ville)
        conditions.append(or_(*(c.icontains(cherche, autoescape=True) for c in colonnes)))
    if type is not None:
        conditions.append(Annonce.type == type)
    if statut is not None:
        conditions.append(Annonce.statut == statut)
    lignes = await session.scalars(
        select(Annonce)
        .where(*conditions)
        .options(selectinload(Annonce.auteur))
        .order_by((Annonce.statut == StatutAnnonce.PROPOSEE).desc(), Annonce.cree_le.desc())
        .limit(500)
    )
    return await avec_inscrits(session, [_vue_equipe(a) for a in lignes])


@routeur.get("/equipe/annonces/{annonce_id}/inscrits", summary="Les personnes inscrites")
async def inscrits(
    annonce_id: UUID,
    _: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> list[InscritVue]:
    return await _inscrits(session, annonce_id)


@routeur.post(
    "/equipe/annonces", status_code=status.HTTP_201_CREATED, summary="Publier une annonce"
)
async def creer(
    saisie: SaisieAnnonce,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> AnnonceEquipe:
    """Sans le droit de publier seul, l'annonce est gardée « proposée » et part à la direction."""
    verifier(saisie)
    seul = principal.publie_seul(GENRE)
    annonce = Annonce(
        **champs(saisie),
        statut=StatutAnnonce.PUBLIEE if seul else StatutAnnonce.PROPOSEE,
        publiee_le=horloge.maintenant() if seul else None,
        auteur=None,
    )
    session.add(annonce)
    await session.flush()
    if not seul:
        tracer(
            session, request, principal, "annonce.preparee", "annonce", annonce.id,
            titre=annonce.titre,
        )  # fmt: skip
        await session.commit()
        await ACCORDS.exiger(
            request, session, principal, "annonce.publication", annonce.id, annonce.titre
        )
    tracer(
        session, request, principal, "annonce.publiee", "annonce", annonce.id, titre=annonce.titre
    )
    await session.commit()
    await _prevenir(request, session, annonce)
    return _vue_equipe(annonce)


@routeur.put("/equipe/annonces/{annonce_id}", summary="Corriger une annonce")
async def corriger(
    annonce_id: UUID,
    saisie: SaisieAnnonce,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> AnnonceEquipe:
    annonce = await trouver(session, annonce_id)
    verifier(saisie, annonce.date_limite)
    if annonce.statut == StatutAnnonce.PUBLIEE:
        await ACCORDS.exiger(
            request, session, principal, "annonce.correction", annonce.id, saisie.titre, saisie
        )
    if saisie.date_limite != annonce.date_limite:
        annonce.rappel_envoye_le = None  # une nouvelle date a droit à son rappel
    if saisie.type == TypeAnnonce.EMPLOI:
        annonce.mise_en_avant_jusqu_au = None
    for champ, valeur in champs(saisie).items():
        setattr(annonce, champ, valeur)
    tracer(
        session, request, principal, "annonce.corrigee", "annonce", annonce.id, titre=annonce.titre
    )
    await session.commit()
    return _vue_equipe(annonce)


@routeur.post("/equipe/annonces/{annonce_id}/publication", summary="Publier une proposition")
async def publier(
    annonce_id: UUID,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> AnnonceEquipe:
    annonce = await trouver(session, annonce_id)
    if annonce.statut == StatutAnnonce.PUBLIEE:
        raise HTTPException(status.HTTP_409_CONFLICT, "Cette annonce est déjà publiée")
    if annonce.date_limite and annonce.date_limite < horloge.maintenant().date():
        raise HTTPException(
            status.HTTP_409_CONFLICT, "La date limite est passée : corrigez-la avant de publier"
        )
    await ACCORDS.exiger(
        request, session, principal, "annonce.publication", annonce.id, annonce.titre
    )
    premiere = annonce.publiee_le is None
    annonce.statut = StatutAnnonce.PUBLIEE
    annonce.motif = ""
    annonce.publiee_le = horloge.maintenant()
    tracer(
        session, request, principal, "annonce.publiee", "annonce", annonce.id, titre=annonce.titre
    )
    await session.commit()
    if premiere:  # remise en ligne : personne n'est prévenu deux fois
        await _prevenir(request, session, annonce)
        await _prevenir_auteur(request, annonce, "est en ligne.")
    return _vue_equipe(annonce)


@routeur.post(
    "/equipe/annonces/{annonce_id}/mise-en-avant",
    summary="Placer une formation en tête du catalogue, avec la mention « Annonce payée »",
)
async def mettre_en_avant(
    annonce_id: UUID,
    saisie: SaisieMiseEnAvant,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> AnnonceEquipe:
    """Le paiement se règle hors de l'outil. Jamais pour un emploi."""
    annonce = await trouver(session, annonce_id)
    if annonce.type != TypeAnnonce.FORMATION or not annonce.publique:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Seule une formation du catalogue public se met en avant"
        )
    if saisie.jusqu_au and saisie.jusqu_au < horloge.maintenant().date():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Cette date est déjà passée")
    await ACCORDS.exiger(
        request, session, principal, "annonce.mise_en_avant", annonce.id, annonce.titre, saisie
    )
    annonce.mise_en_avant_jusqu_au = saisie.jusqu_au
    action = "annonce.mise_en_avant" if saisie.jusqu_au else "annonce.plus_en_avant"
    tracer(session, request, principal, action, "annonce", annonce.id, titre=annonce.titre)
    await session.commit()
    return _vue_equipe(annonce)


@routeur.post("/equipe/annonces/{annonce_id}/refus", summary="Refuser une proposition")
async def refuser(
    annonce_id: UUID,
    refus: Refus,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> AnnonceEquipe:
    annonce = await trouver(session, annonce_id)
    if annonce.statut != StatutAnnonce.PROPOSEE:
        raise HTTPException(status.HTTP_409_CONFLICT, "Cette annonce a déjà été traitée")
    annonce.statut = StatutAnnonce.REFUSEE
    annonce.motif = refus.motif
    tracer(
        session, request, principal, "annonce.refusee", "annonce", annonce.id, titre=annonce.titre
    )
    await session.commit()
    await _prevenir_auteur(request, annonce, "n'est pas publiée. Lisez pourquoi, puis corrigez-la.")
    return _vue_equipe(annonce)


@routeur.post("/equipe/annonces/{annonce_id}/retrait", summary="Retirer une annonce du site")
async def retirer(
    annonce_id: UUID,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> AnnonceEquipe:
    annonce = await trouver(session, annonce_id)
    if annonce.statut != StatutAnnonce.PUBLIEE:
        raise HTTPException(status.HTTP_409_CONFLICT, "Cette annonce n'est pas en ligne")
    annonce.statut = StatutAnnonce.RETIREE
    tracer(
        session, request, principal, "annonce.retiree", "annonce", annonce.id, titre=annonce.titre
    )
    await session.commit()
    return _vue_equipe(annonce)


@routeur.post("/equipe/annonces/{annonce_id}/pourvue", summary="Marquer une annonce pourvue")
async def marquer_pourvue(
    annonce_id: UUID,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> AnnonceEquipe:
    annonce = await trouver(session, annonce_id)
    await pourvoir(session, request, principal, annonce)
    return _vue_equipe(annonce)
