"""Ce que Formation montre à la direction : séries et fiches à approuver, brouillons à finir, et ce
qui attend l'équipe. L'accord ne remplace jamais la relecture d'un professionnel de santé : une
série non relue ne se publie pas. Voir `socle.publication`."""

from typing import Any

from fastapi import Request
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from formation.models import (
    DeclarationPaiement,
    DemandePublication,
    Fiche,
    Inscription,
    JournalAudit,
    Promotion,
    Proposition,
    Serie,
    Staff,
    StatutDeclaration,
    StatutFiche,
    StatutInscription,
    StatutProposition,
    StatutSerie,
    StatutStaff,
)
from formation.rappels import nom_genre
from socle.publication import (
    EN_ATTENTE,
    Accords,
    Apercu,
    Brouillon,
    File,
    Geste,
    Ligne,
    premiers_auteurs,
)
from socle.security import Principal

SERIE, FICHE = "formation:serie", "formation:fiche"
A_RELIRE = "Relecture d'un professionnel de santé"
A_PUBLIER = "Relu : il reste à publier"


async def _apercu_serie(session: AsyncSession, demande: DemandePublication) -> Apercu | None:
    serie = await session.scalar(
        select(Serie)
        .options(selectinload(Serie.questions), selectinload(Serie.promotion))
        .where(Serie.id == demande.objet_id)
    )
    if serie is None:
        return None
    lignes = [
        Ligne(nom="Type", valeur=nom_genre(serie)),
        Ligne(
            nom="Promotion",
            valeur=f"{serie.promotion.filiere} {serie.promotion.annee}, {serie.promotion.ecole}",
        ),
        Ligne(nom="Relecture", valeur=f"Par {serie.relue_par}" if serie.relue_par else A_RELIRE),
        Ligne(nom="Ouverture", valeur=f"{serie.ouvre_le:%d/%m/%Y à %H:%M}"),
        *(Ligne(nom=f"Question {q.rang}", valeur=q.enonce) for q in serie.questions),
    ]
    return Apercu(f"/equipe/promotions/{serie.promotion_id}", serie.modifie_le, lignes)


async def _publier_serie(
    request: Request, session: AsyncSession, auteur: Principal, demande: DemandePublication
) -> None:
    from formation.routes.series import publier

    await publier(demande.objet_id, request, auteur, session)


async def _apercu_fiche(session: AsyncSession, demande: DemandePublication) -> Apercu | None:
    fiche = await session.get(Fiche, demande.objet_id)
    if fiche is None:
        return None
    lignes = [
        Ligne(nom="Relecture", valeur=f"Par {fiche.relue_par}" if fiche.relue_par else A_RELIRE),
        Ligne(nom="Contenu", valeur=fiche.contenu),
    ]
    return Apercu(f"/equipe/promotions/{fiche.promotion_id}/fiches", fiche.modifie_le, lignes)


async def _publier_fiche(
    request: Request, session: AsyncSession, auteur: Principal, demande: DemandePublication
) -> None:
    from formation.routes.fiches import publier

    await publier(demande.objet_id, request, auteur, session)


async def _brouillons(session: AsyncSession, _: Request) -> list[Brouillon]:
    demandes = select(DemandePublication.objet_id).where(DemandePublication.etat == EN_ATTENTE)
    actives = select(Promotion.id).where(Promotion.archivee_le.is_(None))
    series = list(
        await session.scalars(
            select(Serie)
            .options(selectinload(Serie.questions))
            .where(
                Serie.statut != StatutSerie.PUBLIEE,
                Serie.id.not_in(demandes),
                Serie.promotion_id.in_(actives),
            )
            .order_by(Serie.modifie_le)
            .limit(50)
        )
    )
    fiches = list(
        await session.scalars(
            select(Fiche)
            .where(
                Fiche.statut != StatutFiche.PUBLIEE,
                Fiche.id.not_in(demandes),
                Fiche.promotion_id.in_(actives),
            )
            .order_by(Fiche.modifie_le)
            .limit(50)
        )
    )

    def reste(relu: bool, a_corriger: bool) -> str:
        return (
            A_PUBLIER if relu else "Corriger ce que la relecture a noté" if a_corriger else A_RELIRE
        )

    auteurs = {
        **await premiers_auteurs(session, JournalAudit, "serie", [s.id for s in series]),
        **await premiers_auteurs(session, JournalAudit, "fiche", [f.id for f in fiches]),
    }
    return [
        *(
            Brouillon(
                id=s.id,
                titre=s.titre,
                genre=SERIE,
                chemin=f"/equipe/promotions/{s.promotion_id}",
                auteur_id=auteurs.get(s.id),
                modifie_le=s.modifie_le,
                reste=reste(s.statut == StatutSerie.RELUE, any(q.remarque for q in s.questions))
                if s.questions
                else "Écrire les questions",
            )
            for s in series
        ),
        *(
            Brouillon(
                id=f.id,
                titre=f.titre,
                genre=FICHE,
                chemin=f"/equipe/promotions/{f.promotion_id}/fiches",
                auteur_id=auteurs.get(f.id),
                modifie_le=f.modifie_le,
                reste=reste(f.statut == StatutFiche.RELUE, bool(f.remarque)),
            )
            for f in fiches
        ),
    ]


async def _files(session: AsyncSession, _: Request) -> list[File]:
    async def compter(condition: Any) -> int:
        return await session.scalar(select(func.count()).where(condition)) or 0

    files = (
        ("Inscriptions à accepter", Inscription.statut == StatutInscription.EN_ATTENTE),
        (
            "Questions proposées par les étudiants",
            Proposition.statut == StatutProposition.EN_ATTENTE,
        ),
        (
            "Paiements déclarés, à vérifier",
            DeclarationPaiement.statut == StatutDeclaration.EN_ATTENTE,
        ),
        ("Staffs proposés", Staff.statut == StatutStaff.PROPOSE),
    )
    return [File(nom=nom, nombre=await compter(c), chemin="/equipe") for nom, c in files]


ACCORDS = Accords(
    service="formation",
    modele=DemandePublication,
    audit=JournalAudit,
    gestes={
        "serie.publication": Geste(
            SERIE, "Exercice ou examen à publier", _apercu_serie, _publier_serie
        ),
        "fiche.publication": Geste(
            FICHE, "Fiche de cours à publier", _apercu_fiche, _publier_fiche
        ),
    },
    brouillons=_brouillons,
    files=_files,
)
routeur = ACCORDS.routeur()
