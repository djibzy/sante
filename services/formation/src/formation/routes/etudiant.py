"""L'étudiant : entrer dans sa promotion, voir ses inscriptions, effacer ses données."""

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from formation import acces, documents, passage, reglages, staffs
from formation.messager import annoncer
from formation.models import (
    Abonnement,
    Activite,
    DeclarationPaiement,
    Exposant,
    Expose,
    GenrePromotion,
    Inscription,
    JournalAudit,
    Orateur,
    Paiement,
    Presence,
    Promotion,
    Proposition,
    Question,
    ReponseStaff,
    Responsable,
    Revision,
    Serie,
    Staff,
    StatutDeclaration,
    StatutInscription,
    StatutStaff,
    Tentative,
)
from formation.routes import adresse_ip, parametres
from formation.schemas import (
    NOTICE_VERSION,
    DeclarationVue,
    DemandeInscription,
    InscriptionVue,
    PaiementVue,
    PreferencesInscription,
    PromotionVue,
    PropositionVue,
    SaisieDeclaration,
)
from socle.audit import journaliser
from socle.db import session_db
from socle.limites import LimiteParCompte
from socle.security import Principal, principal_requis

routeur = APIRouter(prefix="/api/v1", tags=["étudiant"])
# Un code de promotion ne se devine pas par essais.
ESSAIS_CODE = LimiteParCompte("inscription", 10, 3600)


def vue_inscription(
    inscription: Inscription, declaration: DeclarationPaiement | None = None
) -> InscriptionVue:
    acceptee = inscription.statut == StatutInscription.ACCEPTEE
    return InscriptionVue(
        id=inscription.id,
        statut=inscription.statut,
        matricule=inscription.matricule,
        pseudonyme=inscription.pseudonyme,
        promotion=PromotionVue.model_validate(inscription.promotion),
        lien_telegram=inscription.promotion.lien_telegram if acceptee else "",
        acces=acces.etat(inscription, passage.maintenant()),
        expire_le=inscription.expire_le,
        prix_fcfa=inscription.promotion.prix_fcfa,
        comment_payer=inscription.promotion.comment_payer,
        relances=inscription.relances,
        archivee=inscription.promotion.archivee_le is not None,
        code_parrain=(inscription.code_parrain or "")
        if acceptee and inscription.promotion.jours_parrainage
        else "",
        jours_parrainage=inscription.promotion.jours_parrainage,
        declaration=DeclarationVue.model_validate(declaration) if declaration else None,
    )


async def _les_miennes(session: AsyncSession, principal: Principal) -> list[Inscription]:
    return list(
        await session.scalars(
            select(Inscription)
            .options(selectinload(Inscription.promotion).selectinload(Promotion.abonnement))
            .where(Inscription.compte_id == principal.id)
            .order_by(Inscription.cree_le)
        )
    )


def exiger_notice(acceptee: bool) -> None:
    if not acceptee:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Lisez et acceptez la notice pour vous inscrire"
        )


@routeur.get("/inscriptions", summary="Mes inscriptions")
async def mes_inscriptions(
    principal: Principal = Depends(principal_requis), session: AsyncSession = Depends(session_db)
) -> list[InscriptionVue]:
    miennes = await _les_miennes(session, principal)
    dernieres = {
        d.inscription_id: d  # la plus récente écrase les autres
        for d in await session.scalars(
            select(DeclarationPaiement)
            .where(DeclarationPaiement.inscription_id.in_([i.id for i in miennes]))
            .order_by(DeclarationPaiement.declaree_le)
        )
    }
    return [vue_inscription(i, dernieres.get(i.id)) for i in miennes]


async def _la_mienne(session: AsyncSession, inscription_id: UUID, compte_id: UUID) -> Inscription:
    trouvee = await session.scalar(
        select(Inscription)
        .options(selectinload(Inscription.promotion).selectinload(Promotion.abonnement))
        .where(Inscription.id == inscription_id, Inscription.compte_id == compte_id)
        .with_for_update(of=Inscription)
    )
    if trouvee is None:
        raise acces.introuvable("Inscription")
    return trouvee


@routeur.patch("/inscriptions/{inscription_id}", summary="Recevoir ou non les relances")
async def preferer(
    inscription_id: UUID,
    choix: PreferencesInscription,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> InscriptionVue:
    inscription = await _la_mienne(session, inscription_id, principal.id)
    inscription.relances = choix.relances
    await session.commit()
    return vue_inscription(inscription)


@routeur.post(
    "/inscriptions/{inscription_id}/declaration",
    status_code=status.HTTP_201_CREATED,
    summary="« J'ai payé » : donner la référence de son envoi",
)
async def declarer(
    inscription_id: UUID,
    saisie: SaisieDeclaration,
    request: Request,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> InscriptionVue:
    inscription = await _la_mienne(session, inscription_id, principal.id)
    pack = inscription.promotion
    if pack.genre != GenrePromotion.PACK or not pack.prix_fcfa:
        raise HTTPException(status.HTTP_409_CONFLICT, "Il n'y a rien à payer ici")
    if inscription.statut == StatutInscription.REFUSEE:
        raise HTTPException(status.HTTP_409_CONFLICT, "Cette demande est refusée")
    en_attente = await session.scalar(
        select(DeclarationPaiement.id).where(
            DeclarationPaiement.inscription_id == inscription.id,
            DeclarationPaiement.statut == StatutDeclaration.EN_ATTENTE,
        )
    )
    if en_attente is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Votre paiement est déjà déclaré : l'équipe le vérifie"
        )
    declaration = DeclarationPaiement(
        inscription_id=inscription.id,
        moyen=saisie.moyen,
        reference=saisie.reference,
        statut=StatutDeclaration.EN_ATTENTE,
        declaree_le=passage.maintenant(),
    )
    session.add(declaration)
    await session.commit()
    service = parametres(request)
    await annoncer(
        service,
        await staffs.gestion(session),
        f"Un paiement est déclaré pour « {pack.titre} » : vérifiez l'argent reçu. "
        f"{service.url_publique}/equipe/promotions/{pack.id}",
    )
    return vue_inscription(inscription, declaration)


@routeur.get(
    "/promotions/{promotion_id}/attestation.pdf", summary="Mon attestation de participation"
)
async def attestation(
    promotion_id: UUID,
    request: Request,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> Response:
    """Ce que l'étudiant a présenté et suivi, rien d'autre : ce n'est pas un diplôme."""
    moi = await acces.membre(session, promotion_id, principal.id)
    tenus = (Staff.promotion_id == promotion_id, Staff.statut == StatutStaff.TERMINE)
    presentes = await session.scalars(
        select(Staff)
        .join(Exposant, Exposant.staff_id == Staff.id)
        .where(*tenus, Exposant.inscription_id == moi.id)
        .order_by(Staff.prevu_le)
    )
    suivis = await session.scalars(
        select(Staff)
        .join(Presence, Presence.staff_id == Staff.id)
        .where(*tenus, Presence.inscription_id == moi.id)
        .order_by(Staff.prevu_le)
    )
    les_presentes = list(presentes)
    les_suivis = [s for s in suivis if s not in les_presentes]
    if not (les_presentes or les_suivis):
        raise HTTPException(
            status.HTTP_409_CONFLICT, "L'attestation s'ouvre après votre premier staff"
        )
    responsable = (await reglages.lire(session)).responsable
    contenu = documents.attestation(
        moi, les_presentes, les_suivis, responsable, passage.maintenant()
    )
    journaliser(
        session,
        JournalAudit,
        action="attestation.telechargee",
        acteur_id=principal.id,
        objet_type="inscription",
        objet_id=moi.id,
        adresse_ip=adresse_ip(request),
    )
    await session.commit()
    return documents.reponse(contenu, "attestation.pdf")


@routeur.post(
    "/inscriptions",
    status_code=status.HTTP_201_CREATED,
    summary="Demander à entrer dans une promotion, avec son code",
    dependencies=[Depends(ESSAIS_CODE)],
)
async def demander(
    demande: DemandeInscription,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> InscriptionVue:
    exiger_notice(demande.accepte_notice)
    promotion = await session.scalar(
        select(Promotion)
        .options(selectinload(Promotion.abonnement))
        .where(
            Promotion.code == demande.code.upper().replace(" ", ""),
            Promotion.est_ouverte,
            Promotion.genre == GenrePromotion.CLASSE,
        )
    )
    if promotion is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, "Code inconnu : vérifiez-le auprès de l'équipe"
        )
    deja = await session.scalar(
        select(Inscription.id).where(
            Inscription.promotion_id == promotion.id, Inscription.compte_id == principal.id
        )
    )
    if deja is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Vous avez déjà demandé cette promotion")
    inscription = Inscription(
        promotion=promotion,
        compte_id=principal.id,
        nom=principal.nom[:120],
        pseudonyme=demande.pseudonyme,
        statut=StatutInscription.EN_ATTENTE,
        notice_version=NOTICE_VERSION,
        notice_acceptee_le=passage.maintenant(),
    )
    session.add(inscription)
    await session.commit()
    return vue_inscription(inscription)


@routeur.get("/moi/donnees", summary="Télécharger mes données de Formation")
async def mes_donnees(
    principal: Principal = Depends(principal_requis), session: AsyncSession = Depends(session_db)
) -> dict[str, Any]:
    inscriptions = await _les_miennes(session, principal)
    lignes = await session.execute(
        select(Tentative, Serie)
        .join(Serie, Serie.id == Tentative.serie_id)
        .options(selectinload(Tentative.reponses))
        .where(Tentative.inscription_id.in_([i.id for i in inscriptions]))
        .order_by(Tentative.commencee_le)
    )
    instant = passage.maintenant()
    return {
        "inscriptions": [
            {
                **vue_inscription(i).model_dump(mode="json"),
                "nom": i.nom,
                "ecole": i.ecole,
                "filiere": i.filiere,
                "demandee_le": i.cree_le.isoformat(),
                "notice_version": i.notice_version,
                "conditions_acceptees_le": i.conditions_acceptees_le.isoformat()
                if i.conditions_acceptees_le
                else None,
                "derniere_reponse_le": i.active_le.isoformat() if i.active_le else None,
                "invite_par_un_ami": i.parrain_id is not None,
            }
            for i in inscriptions
        ],
        "paiements": [
            PaiementVue.model_validate(p).model_dump(mode="json")
            for p in await session.scalars(
                select(Paiement)
                .where(Paiement.inscription_id.in_([i.id for i in inscriptions]))
                .order_by(Paiement.enregistre_le)
            )
        ],
        "paiements_declares": [
            DeclarationVue.model_validate(d).model_dump(mode="json")
            for d in await session.scalars(
                select(DeclarationPaiement)
                .where(DeclarationPaiement.inscription_id.in_([i.id for i in inscriptions]))
                .order_by(DeclarationPaiement.declaree_le)
            )
        ],
        "semaines_de_travail": [
            jour.isoformat()
            for jour in await session.scalars(
                select(Activite.semaine)
                .where(Activite.inscription_id.in_([i.id for i in inscriptions]))
                .order_by(Activite.semaine)
            )
        ],
        "ecoles_suivies": list(
            await session.scalars(
                select(Abonnement.ecole)
                .join(Responsable, Responsable.abonnement_id == Abonnement.id)
                .where(Responsable.compte_id == principal.id)
            )
        ),
        "revision": [
            {"question": enonce, "palier": fiche.palier, "a_revoir_le": fiche.revoir_le.isoformat()}
            for fiche, enonce in (
                await session.execute(
                    select(Revision, Question.enonce)
                    .join(Question, Question.id == Revision.question_id)
                    .where(Revision.inscription_id.in_([i.id for i in inscriptions]))
                    .order_by(Revision.revoir_le)
                )
            ).all()
        ],
        "exposes": [
            {
                "titre": e.titre,
                "prevu_le": e.prevu_le.isoformat(),
                "note": e.note if o.note is None else o.note,
                "appreciation": o.appreciation or e.appreciation,
            }
            for e, o in (
                await session.execute(
                    select(Expose, Orateur)
                    .join(Orateur, Orateur.expose_id == Expose.id)
                    .where(Orateur.inscription_id.in_([i.id for i in inscriptions]))
                    .order_by(Expose.prevu_le)
                )
            ).all()
        ],
        "staffs_proposes": [
            {
                "sujet": s.sujet,
                "plan": s.plan,
                "motivation": s.motivation,
                "disponibilites": s.disponibilites,
                "statut": s.statut,
                "reponse_de_l_equipe": s.motif,
                "prevu_le": s.prevu_le.isoformat() if s.prevu_le else None,
                "questions": s.questions,
            }
            for s in await session.scalars(
                select(Staff)
                .join(Exposant, Exposant.staff_id == Staff.id)
                .where(Exposant.inscription_id.in_([i.id for i in inscriptions]))
                .order_by(Staff.cree_le)
            )
        ],
        "staffs_suivis": [
            {"sujet": sujet, "arrivee_le": arrivee.isoformat()}
            for sujet, arrivee in (
                await session.execute(
                    select(Staff.sujet, Presence.arrivee_le)
                    .join(Presence, Presence.staff_id == Staff.id)
                    .where(Presence.inscription_id.in_([i.id for i in inscriptions]))
                    .order_by(Presence.arrivee_le)
                )
            ).all()
        ],
        "reponses_aux_staffs": [
            {
                "sujet": staff.sujet,
                "question": staff.questions[r.rang - 1]["enonce"],
                "votre_reponse": staff.questions[r.rang - 1]["choix"][r.choix],
                "correcte": r.correcte if staff.statut == StatutStaff.TERMINE else None,
                "repondue_le": r.repondue_le.isoformat(),
            }
            for r, staff in (
                await session.execute(
                    select(ReponseStaff, Staff)
                    .join(Staff, Staff.id == ReponseStaff.staff_id)
                    .where(ReponseStaff.inscription_id.in_([i.id for i in inscriptions]))
                    .order_by(ReponseStaff.repondue_le)
                )
            ).all()
        ],
        "questions_proposees": [
            PropositionVue.model_validate(p).model_dump(mode="json")
            for p in await session.scalars(
                select(Proposition)
                .where(Proposition.inscription_id.in_([i.id for i in inscriptions]))
                .order_by(Proposition.cree_le)
            )
        ],
        "tentatives": [
            {
                "serie": serie.titre,
                "commencee_le": essai.commencee_le.isoformat(),
                "terminee_le": essai.terminee_le.isoformat() if essai.terminee_le else None,
                "reponses_envoyees": sum(r.repondue_le is not None for r in essai.reponses),
                # Un quiz encore ouvert ne livre pas son score par ce chemin.
                "score": essai.score if passage.resultats_visibles(serie, instant) else None,
            }
            for essai, serie in lignes.all()
        ],
    }


@routeur.delete(
    "/moi/donnees", status_code=status.HTTP_204_NO_CONTENT, summary="Effacer mes données"
)
async def effacer(
    principal: Principal = Depends(principal_requis), session: AsyncSession = Depends(session_db)
) -> None:
    """Inscriptions, tentatives, réponses, questions et staffs proposés ; l'étudiant sort de la
    liste des orateurs, et le responsable d'école perd son accès. Un paiement reste, sans lien
    avec la personne. Le journal garde qu'un effacement a eu lieu."""
    await session.execute(delete(Responsable).where(Responsable.compte_id == principal.id))
    await session.execute(delete(Inscription).where(Inscription.compte_id == principal.id))
    journaliser(session, JournalAudit, action="etudiant.efface", acteur_id=principal.id)
    await session.commit()
