"""Les écoles abonnées : l'équipe tient l'abonnement ; la personne désignée par l'école suit ses
classes, en lecture seule."""

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from formation import abonnements, acces, documents, passage, reglages
from formation.models import (
    Abonnement,
    Facture,
    GenrePromotion,
    Inscription,
    JournalAudit,
    Paiement,
    Promotion,
    Responsable,
    StatutInscription,
)
from formation.routes import GESTION, adresse_ip
from formation.routes.progression import de_la_promotion, en_tableau
from formation.schemas import (
    AbonnementVue,
    ClasseEcole,
    CodeEcole,
    EcoleVue,
    FactureVue,
    PaiementVue,
    ProgressionEtudiant,
    PromotionVue,
    RattachementClasse,
    ResponsableVue,
    SaisieAbonnement,
)
from socle.audit import journaliser
from socle.db import session_db
from socle.limites import LimiteParCompte
from socle.security import Principal, principal_requis

routeur = APIRouter(prefix="/api/v1/ecole", tags=["école"])
routeur_equipe = APIRouter(prefix="/api/v1/equipe", tags=["abonnements"])
ESSAIS_CODE = LimiteParCompte("code-ecole", 10, 3600)


def _en_cours(abonnement: Abonnement) -> bool:
    return abonnement.fin >= passage.maintenant().date()


async def _classes(
    session: AsyncSession, identifiants: list[UUID]
) -> dict[UUID, list[tuple[Promotion, int]]]:
    """Les classes de chaque abonnement, avec leur nombre d'étudiants acceptés."""
    nombre = func.count(Inscription.id).filter(Inscription.statut == StatutInscription.ACCEPTEE)
    lignes = await session.execute(
        select(Promotion, nombre)
        .outerjoin(Inscription, Inscription.promotion_id == Promotion.id)
        .where(Promotion.abonnement_id.in_(identifiants))
        .group_by(Promotion.id)
        .order_by(Promotion.annee, Promotion.cree_le)
    )
    par_abonnement: dict[UUID, list[tuple[Promotion, int]]] = {i: [] for i in identifiants}
    for promotion, acceptes in lignes.all():
        if promotion.abonnement_id is not None:
            par_abonnement[promotion.abonnement_id].append((promotion, acceptes))
    return par_abonnement


# --- L'école ---------------------------------------------------------------------------------


@routeur.get("", summary="Les écoles que je suis")
async def mes_ecoles(
    principal: Principal = Depends(principal_requis), session: AsyncSession = Depends(session_db)
) -> list[EcoleVue]:
    suivies = list(
        await session.scalars(
            select(Abonnement)
            .join(Responsable, Responsable.abonnement_id == Abonnement.id)
            .where(Responsable.compte_id == principal.id)
            .order_by(Abonnement.ecole)
        )
    )
    classes = await _classes(session, [a.id for a in suivies])
    return [
        EcoleVue(
            id=a.id,
            ecole=a.ecole,
            places=a.places,
            places_prises=sum(n for p, n in classes[a.id] if p.archivee_le is None),
            fin=a.fin,
            en_cours=_en_cours(a),
            promotions=[
                ClasseEcole(**PromotionVue.model_validate(p).model_dump(), acceptes=n)
                for p, n in classes[a.id]
            ],
        )
        for a in suivies
    ]


@routeur.post(
    "",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Entrer le code remis à l'école",
    dependencies=[Depends(ESSAIS_CODE)],
)
async def entrer_code(
    demande: CodeEcole,
    request: Request,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> None:
    """Le code ne sert qu'une fois : transmis plus loin, il n'ouvre plus rien."""
    abonnement = await session.scalar(
        select(Abonnement)
        .where(Abonnement.code_responsable == demande.code.upper().replace(" ", ""))
        .with_for_update()
    )
    if abonnement is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, "Code inconnu ou déjà utilisé : demandez-en un à l'équipe"
        )
    deja = await session.scalar(
        select(Responsable.id).where(
            Responsable.abonnement_id == abonnement.id, Responsable.compte_id == principal.id
        )
    )
    if deja is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Vous suivez déjà cette école")
    session.add(
        Responsable(abonnement_id=abonnement.id, compte_id=principal.id, nom=principal.nom[:120])
    )
    abonnement.code_responsable = None
    _tracer(session, request, principal, "responsable.ajoute", abonnement.id)
    await session.commit()


async def _ma_classe(session: AsyncSession, promotion_id: UUID, principal: Principal) -> None:
    abonnement = await session.scalar(
        select(Abonnement)
        .join(Promotion, Promotion.abonnement_id == Abonnement.id)
        .join(Responsable, Responsable.abonnement_id == Abonnement.id)
        .where(Promotion.id == promotion_id, Responsable.compte_id == principal.id)
    )
    if abonnement is None:
        raise acces.introuvable("Promotion")
    if not _en_cours(abonnement):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "L'abonnement de votre école est terminé")


@routeur.get("/promotions/{promotion_id}/progression", summary="Progression d'une classe")
async def progression(
    promotion_id: UUID,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> list[ProgressionEtudiant]:
    await _ma_classe(session, promotion_id, principal)
    return await de_la_promotion(session, promotion_id)


@routeur.get("/promotions/{promotion_id}/progression.csv", summary="Pour un tableur")
async def progression_csv(
    promotion_id: UUID,
    request: Request,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> Response:
    await _ma_classe(session, promotion_id, principal)
    return await en_tableau(session, promotion_id, request, principal)


# --- L'équipe --------------------------------------------------------------------------------


def _tracer(
    session: AsyncSession,
    request: Request,
    principal: Principal,
    action: str,
    abonnement_id: UUID,
    details: dict[str, Any] | None = None,
) -> None:
    journaliser(
        session,
        JournalAudit,
        action=action,
        acteur_id=principal.id,
        objet_type="abonnement",
        objet_id=abonnement_id,
        details=details,
        adresse_ip=adresse_ip(request),
    )


async def _vues(session: AsyncSession, liste: list[Abonnement]) -> list[AbonnementVue]:
    identifiants = [a.id for a in liste]
    classes = await _classes(session, identifiants)
    responsables = list(
        await session.scalars(
            select(Responsable)
            .where(Responsable.abonnement_id.in_(identifiants))
            .order_by(Responsable.cree_le)
        )
    )
    paiements = list(
        await session.scalars(
            select(Paiement)
            .where(Paiement.abonnement_id.in_(identifiants))
            .order_by(Paiement.enregistre_le.desc(), Paiement.id.desc())
        )
    )
    factures = list(
        await session.scalars(
            select(Facture)
            .where(Facture.abonnement_id.in_(identifiants))
            .order_by(Facture.annee.desc(), Facture.rang.desc())
        )
    )
    return [
        AbonnementVue(
            id=a.id,
            ecole=a.ecole,
            places=a.places,
            places_prises=sum(n for p, n in classes[a.id] if p.archivee_le is None),
            prix_par_etudiant_fcfa=a.prix_par_etudiant_fcfa,
            fin=a.fin,
            en_cours=_en_cours(a),
            note=a.note,
            code_responsable=a.code_responsable,
            attendu_fcfa=a.places * a.prix_par_etudiant_fcfa,
            recu_fcfa=sum(
                p.montant_fcfa for p in paiements if p.abonnement_id == a.id and not p.annule_le
            ),
            promotions=[PromotionVue.model_validate(p) for p, _ in classes[a.id]],
            responsables=[
                ResponsableVue.model_validate(r) for r in responsables if r.abonnement_id == a.id
            ],
            paiements=[PaiementVue.model_validate(p) for p in paiements if p.abonnement_id == a.id],
            factures=[FactureVue.model_validate(f) for f in factures if f.abonnement_id == a.id],
        )
        for a in liste
    ]


@routeur_equipe.get("/abonnements", summary="Écoles abonnées")
async def lister(
    _: Principal = Depends(GESTION), session: AsyncSession = Depends(session_db)
) -> list[AbonnementVue]:
    return await _vues(
        session,
        list(await session.scalars(select(Abonnement).order_by(Abonnement.fin.desc()))),
    )


@routeur_equipe.post(
    "/abonnements", status_code=status.HTTP_201_CREATED, summary="Abonner une école"
)
async def creer(
    saisie: SaisieAbonnement,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> AbonnementVue:
    abonnement = Abonnement(**saisie.model_dump())
    session.add(abonnement)
    await session.flush()
    _tracer(
        session,
        request,
        principal,
        "abonnement.cree",
        abonnement.id,
        saisie.model_dump(mode="json", exclude={"note"}),
    )
    await session.commit()
    return (await _vues(session, [abonnement]))[0]


@routeur_equipe.put("/abonnements/{abonnement_id}", summary="Places, prix, date de fin")
async def modifier(
    abonnement_id: UUID,
    saisie: SaisieAbonnement,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> AbonnementVue:
    abonnement = await abonnements.verrouiller(session, abonnement_id)
    for champ, valeur in saisie.model_dump().items():
        setattr(abonnement, champ, valeur)
    abonnements.exiger_places(abonnement, await abonnements.prises(session, abonnement.id))
    _tracer(
        session,
        request,
        principal,
        "abonnement.modifie",
        abonnement.id,
        saisie.model_dump(mode="json", exclude={"note"}),
    )
    await session.commit()
    return (await _vues(session, [abonnement]))[0]


@routeur_equipe.post(
    "/abonnements/{abonnement_id}/code", summary="Nouveau code pour la personne de l'école"
)
async def renouveler_code(
    abonnement_id: UUID,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> AbonnementVue:
    abonnement = await abonnements.verrouiller(session, abonnement_id)
    abonnement.code_responsable = abonnements.nouveau_code(10)
    _tracer(session, request, principal, "abonnement.code", abonnement.id)
    await session.commit()
    return (await _vues(session, [abonnement]))[0]


@routeur_equipe.get("/abonnements/{abonnement_id}/devis.pdf", summary="Devis à remettre à l'école")
async def devis(
    abonnement_id: UUID,
    _: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> Response:
    abonnement = await session.get(Abonnement, abonnement_id)
    if abonnement is None:
        raise acces.introuvable("Abonnement")
    emetteur = await _emetteur(session)
    return documents.reponse(
        documents.devis(abonnement, emetteur, passage.maintenant()), "devis.pdf"
    )


async def _emetteur(session: AsyncSession) -> str:
    texte = (await reglages.lire(session)).emetteur
    if not texte:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Écrivez d'abord, dans les réglages, qui émet les devis et les factures",
        )
    return texte


@routeur_equipe.post(
    "/abonnements/{abonnement_id}/factures",
    status_code=status.HTTP_201_CREATED,
    summary="Émettre une facture : son numéro est définitif",
)
async def facturer(
    abonnement_id: UUID,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> FactureVue:
    emetteur = await _emetteur(session)
    abonnement = await abonnements.verrouiller(session, abonnement_id)
    instant = passage.maintenant()
    # Les numéros se suivent sans trou : une seule facture s'écrit à la fois.
    await session.execute(select(func.pg_advisory_xact_lock(func.hashtext("factures"))))
    dernier = await session.scalar(
        select(func.max(Facture.rang)).where(Facture.annee == instant.year)
    )
    facture = Facture(
        abonnement_id=abonnement.id,
        annee=instant.year,
        rang=(dernier or 0) + 1,
        emise_le=instant,
        emetteur=emetteur,
        ecole=abonnement.ecole,
        places=abonnement.places,
        prix_par_etudiant_fcfa=abonnement.prix_par_etudiant_fcfa,
        fin=abonnement.fin,
    )
    session.add(facture)
    _tracer(
        session,
        request,
        principal,
        "abonnement.facture",
        abonnement.id,
        {"numero": facture.numero, "total_fcfa": facture.places * facture.prix_par_etudiant_fcfa},
    )
    await session.commit()
    return FactureVue.model_validate(facture)


@routeur_equipe.get("/factures/{facture_id}/facture.pdf", summary="Une facture émise")
async def facture_pdf(
    facture_id: UUID,
    _: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> Response:
    facture = await session.get(Facture, facture_id)
    if facture is None:
        raise acces.introuvable("Facture")
    return documents.reponse(documents.facture(facture), f"{facture.numero}.pdf")


@routeur_equipe.delete(
    "/responsables/{responsable_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Retirer l'accès d'une personne de l'école",
)
async def retirer(
    responsable_id: UUID,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> None:
    responsable = await session.get(Responsable, responsable_id)
    if responsable is None:
        raise acces.introuvable("Responsable")
    _tracer(session, request, principal, "responsable.retire", responsable.abonnement_id)
    await session.delete(responsable)
    await session.commit()


@routeur_equipe.put(
    "/promotions/{promotion_id}/abonnement",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Rattacher une classe à l'abonnement de son école, ou l'en détacher",
)
async def rattacher(
    promotion_id: UUID,
    demande: RattachementClasse,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> None:
    promotion = await acces.promotion(session, promotion_id)
    if promotion.genre != GenrePromotion.CLASSE:
        raise HTTPException(status.HTTP_409_CONFLICT, "Un pack se vend à chaque étudiant")
    ancien, nouveau = promotion.abonnement_id, demande.abonnement_id
    if nouveau is not None:
        abonnement = await abonnements.verrouiller(session, nouveau)
        promotion.abonnement_id = nouveau
        await session.flush()
        abonnements.exiger_places(abonnement, await abonnements.prises(session, nouveau))
    promotion.abonnement_id = nouveau
    cible = nouveau or ancien
    if cible is not None:
        action = "abonnement.classe_ajoutee" if nouveau else "abonnement.classe_retiree"
        _tracer(session, request, principal, action, cible, {"promotion": str(promotion_id)})
    await session.commit()
