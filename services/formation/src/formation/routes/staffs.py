"""Les staffs : s'inscrire à la communauté, proposer un sujet, le préparer ; côté équipe, choisir,
fixer la date, relire l'exercice et tenir la séance."""

import re
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from formation import acces, conduite, passage, staffs
from formation.config import ROLE_ADMIN_FORMATION
from formation.messager import Message, prevenir
from formation.models import (
    Etape,
    Exposant,
    GenrePromotion,
    GenreStaff,
    Inscription,
    JournalAudit,
    Presence,
    Promotion,
    ReponseStaff,
    Staff,
    StatutInscription,
    StatutQuestions,
    StatutStaff,
)
from formation.routes import EQUIPE, GESTION, RELECTURE, adresse_ip, parametres
from formation.routes.etudiant import exiger_notice, vue_inscription
from formation.routes.exposes import avis
from formation.schemas import (
    NOTICE_VERSION,
    AnnulationStaff,
    DateStaff,
    DecisionStaff,
    DemandeStaffs,
    ExposantVue,
    GesteStaff,
    InscriptionVue,
    MesStaffs,
    OrateurVue,
    OuvertureStaffs,
    PromotionVue,
    RelectureStaff,
    ResultatStaff,
    SaisieCandidature,
    SaisiePreparation,
    StaffEquipe,
    StaffExposant,
    StaffVue,
)
from socle.audit import journaliser
from socle.db import session_db
from socle.security import Principal, principal_requis

routeur = APIRouter(prefix="/api/v1", tags=["staffs"])
A_DECIDER = (StatutStaff.PROPOSE, StatutStaff.A_CORRIGER)
CANDIDATURES_MAX = 3
MODELE = (
    "Votre exposé, en 5 minutes :\n"
    "• Introduction (1 min) : présentez-vous, puis donnez vos objectifs.\n"
    "• Corps (3 min) : vos trois points.\n"
    "• Conclusion et remerciements (1 min) : l'essentiel à retenir, puis invitez aux questions.\n\n"
    "Préparez aussi un support et 3 à 5 questions pour l'exercice : un professionnel de santé les "
    "relira. N'y mettez jamais le cas d'un vrai patient."
)


# --- Vues -------------------------------------------------------------------------------------


def _vue(staff: Staff, *, noms: bool = True) -> StaffVue:
    return StaffVue(
        id=staff.id,
        genre=staff.genre,
        sujet=staff.sujet,
        plan=staff.plan,
        motivation=staff.motivation,
        prevu_le=staff.prevu_le,
        support=staff.support,
        statut=staff.statut,
        etape=staff.etape,
        exposants=[
            ExposantVue(
                nom=e.inscription.nom,
                ecole=e.inscription.ecole or staff.promotion.ecole,
                filiere=e.inscription.filiere or staff.promotion.filiere,
                a_confirme=e.confirme_le is not None,
            )
            for e in sorted(staff.exposants, key=lambda e: e.inscription.numero)
        ]
        if noms
        else [],
        serie_id=staff.serie_id,
    )


def _mon_avis(staff: Staff, moi: Inscription) -> tuple[int | None, str]:
    if staff.expose is None:
        return None, ""
    for orateur in staff.expose.orateurs:
        if orateur.inscription_id == moi.id:
            return avis(staff.expose, orateur)
    return staff.expose.note, staff.expose.appreciation


def _orateurs(staff: Staff) -> list[OrateurVue]:
    """Les notes à part de chaque exposant, pour la gestion."""
    if staff.expose is None:
        return []
    exposants = {e.inscription_id: e.inscription for e in staff.exposants}
    return [
        OrateurVue(
            inscription_id=o.inscription_id,
            pseudonyme=exposants[o.inscription_id].pseudonyme,
            nom=exposants[o.inscription_id].nom,
            note=o.note,
            appreciation=o.appreciation,
        )
        for o in staff.expose.orateurs
        if o.inscription_id in exposants
    ]


def _pour_exposant(staff: Staff, moi: Inscription) -> StaffExposant:
    note, appreciation = _mon_avis(staff, moi)
    return StaffExposant(
        **_vue(staff).model_dump(),
        est_auteur=staff.auteur_id == moi.id,
        disponibilites=staff.disponibilites,
        motif=staff.motif,
        questions=staff.questions,
        statut_questions=staff.statut_questions,
        motif_questions=staff.motif_questions,
        j_ai_confirme=any(e.confirme_le for e in staff.exposants if e.inscription_id == moi.id),
        note=note,
        appreciation=appreciation,
    )


async def _pour_equipe(
    session: AsyncSession, liste: list[Staff], principal: Principal
) -> list[StaffEquipe]:
    """La gestion voit tout. Le professionnel qui relit voit les questions, pas les étudiants."""
    gestion = principal.a_role(ROLE_ADMIN_FORMATION)
    identifiants = [s.id for s in liste]
    presents = {
        i: n
        for i, n in (
            await session.execute(
                select(Presence.staff_id, func.count())
                .where(Presence.staff_id.in_(identifiants))
                .group_by(Presence.staff_id)
            )
        ).all()
    }
    resultats: dict[UUID, list[ResultatStaff]] = {i: [] for i in identifiants}
    if gestion:
        bonnes = func.count().filter(ReponseStaff.correcte)
        for i, pseudonyme, nom, n in (
            await session.execute(
                select(ReponseStaff.staff_id, Inscription.pseudonyme, Inscription.nom, bonnes)
                .join(Inscription, Inscription.id == ReponseStaff.inscription_id)
                .where(ReponseStaff.staff_id.in_(identifiants))
                .group_by(
                    ReponseStaff.staff_id,
                    Inscription.id,
                    Inscription.pseudonyme,
                    Inscription.nom,
                    Inscription.numero,
                )
                .order_by(bonnes.desc(), Inscription.numero)
            )
        ).all():
            resultats[i].append(ResultatStaff(pseudonyme=pseudonyme, nom=nom, bonnes=n))
    return [
        StaffEquipe(
            **_vue(s, noms=gestion).model_dump(),
            disponibilites=s.disponibilites if gestion else "",
            motif=s.motif,
            questions=s.questions,
            statut_questions=s.statut_questions,
            motif_questions=s.motif_questions,
            relue_par=s.relue_par,
            fin_etape_le=s.fin_etape_le,
            rang=s.rang,
            expose_id=s.expose_id,
            note=s.expose.note if s.expose and gestion else None,
            appreciation=s.expose.appreciation if s.expose and gestion else "",
            orateurs=_orateurs(s) if gestion else [],
            presents=presents.get(s.id, 0),
            resultats=resultats[s.id],
        )
        for s in liste
    ]


async def _un_pour_equipe(
    session: AsyncSession, identifiant: UUID, principal: Principal
) -> StaffEquipe:
    return (await _pour_equipe(session, [await staffs.lire(session, identifiant)], principal))[0]


def _tracer(
    session: AsyncSession, request: Request, principal: Principal, action: str, staff: Staff
) -> None:
    journaliser(
        session,
        JournalAudit,
        action=action,
        acteur_id=principal.id,
        objet_type="staff",
        objet_id=staff.id,
        details={"statut": staff.statut},
        adresse_ip=adresse_ip(request),
    )


async def _prevenir_exposants(request: Request, staff: Staff, texte: str) -> None:
    reglages = parametres(request)
    adresse = f"{reglages.url_publique}/staffs/{staff.promotion_id}"
    comptes = [e.inscription.compte_id for e in staff.exposants]
    await prevenir(reglages, [Message(c, f"{texte}\n\n{adresse}") for c in comptes])


async def _prevenir_gestion(
    session: AsyncSession, request: Request, staff: Staff, texte: str
) -> None:
    reglages = parametres(request)
    adresse = f"{reglages.url_publique}/equipe/promotions/{staff.promotion_id}/staffs"
    comptes = await staffs.responsables(session, staff)
    await prevenir(reglages, [Message(c, f"{texte}\n{adresse}") for c in comptes])


# --- Entrer -----------------------------------------------------------------------------------


@routeur.get("/staffs", summary="Les groupes de staffs ouverts à toutes les écoles")
async def ouverts(session: AsyncSession = Depends(session_db)) -> list[OuvertureStaffs]:
    """Sans compte : l'année et les sujets qui viennent, jamais un nom."""
    promotions = list(
        await session.scalars(
            select(Promotion)
            .where(Promotion.genre == GenrePromotion.COMMUNAUTE, Promotion.est_ouverte)
            .order_by(Promotion.annee)
        )
    )
    prochains = list(
        await session.scalars(
            select(Staff)
            .options(*staffs.FICHE)
            .where(
                Staff.promotion_id.in_([p.id for p in promotions]),
                Staff.statut == StatutStaff.RETENU,
                Staff.prevu_le > passage.maintenant(),
            )
            .order_by(Staff.prevu_le)
        )
    )
    return [
        OuvertureStaffs(
            promotion=PromotionVue.model_validate(p),
            prochains=[
                _vue(s, noms=False).model_copy(update={"support": "", "motivation": ""})
                for s in prochains
                if s.promotion_id == p.id
            ][:3],
        )
        for p in promotions
    ]


@routeur.post(
    "/staffs/groupes/{promotion_id}/inscriptions",
    status_code=status.HTTP_201_CREATED,
    summary="Demander à entrer dans les staffs de son année, quelle que soit son école",
)
async def s_inscrire(
    promotion_id: UUID,
    demande: DemandeStaffs,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> InscriptionVue:
    exiger_notice(demande.accepte_notice)
    promotion = await acces.promotion(session, promotion_id)
    if promotion.genre != GenrePromotion.COMMUNAUTE or not promotion.est_ouverte:
        raise acces.introuvable("Groupe de staffs")
    await session.refresh(promotion, ["abonnement"])
    deja = await session.scalar(
        select(Promotion.titre)
        .join(Inscription, Inscription.promotion_id == Promotion.id)
        .where(
            Promotion.genre == GenrePromotion.COMMUNAUTE,
            Inscription.compte_id == principal.id,
            (Inscription.statut != StatutInscription.REFUSEE) | (Promotion.id == promotion_id),
        )
    )
    if deja is not None:
        raise staffs.refus(f"Vous êtes déjà inscrit : {deja}")
    inscription = Inscription(
        promotion=promotion,
        compte_id=principal.id,
        nom=principal.nom[:120],
        pseudonyme=demande.pseudonyme,
        ecole=demande.ecole,
        filiere=demande.filiere,
        statut=StatutInscription.EN_ATTENTE,
        notice_version=NOTICE_VERSION,
        notice_acceptee_le=passage.maintenant(),
    )
    session.add(inscription)
    await session.commit()
    return vue_inscription(inscription)


# --- L'étudiant -------------------------------------------------------------------------------


@routeur.get("/promotions/{promotion_id}/staffs", summary="Le programme, et mes staffs")
async def les_miens(
    promotion_id: UUID,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> MesStaffs:
    moi = await acces.membre(session, promotion_id, principal.id)
    liste = list(
        await session.scalars(
            select(Staff)
            .options(*staffs.FICHE)
            .where(Staff.promotion_id == promotion_id)
            .order_by(Staff.prevu_le.nulls_last(), Staff.cree_le)
        )
    )
    a_moi = [s for s in liste if any(e.inscription_id == moi.id for e in s.exposants)]
    return MesStaffs(
        promotion=PromotionVue.model_validate(moi.promotion),
        lien_telegram=moi.promotion.lien_telegram,
        telegram_relie=await staffs.groupe_de(session, promotion_id) is not None,
        programme=[_vue(s) for s in liste if s.statut in (StatutStaff.RETENU, StatutStaff.TERMINE)],
        les_miens=[_pour_exposant(s, moi) for s in a_moi],
    )


async def _coexposants(
    session: AsyncSession, moi: Inscription, matricules: list[str]
) -> list[Exposant]:
    """Moi, et les camarades nommés par leur matricule, du même groupe."""
    numeros = set()
    for matricule in matricules:
        trouve = re.fullmatch(r"YS-\d{2}-(\d{1,9})", matricule.upper().replace(" ", ""))
        if trouve is None:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT, f"Matricule illisible : {matricule}"
            )
        numeros.add(int(trouve[1]))
    numeros.discard(moi.numero)
    autres = list(
        await session.scalars(
            select(Inscription).where(
                Inscription.numero.in_(numeros),
                Inscription.promotion_id == moi.promotion_id,
                Inscription.statut == StatutInscription.ACCEPTEE,
            )
        )
    )
    if len(autres) != len(numeros):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "Un des matricules n'est pas dans votre groupe : vérifiez-le avec votre camarade",
        )
    return [Exposant(inscription_id=i.id) for i in [moi, *autres]]


def _remplir(staff: Staff, saisie: SaisieCandidature) -> None:
    staff.sujet, staff.plan = saisie.sujet, saisie.plan
    staff.motivation, staff.disponibilites = saisie.motivation, saisie.disponibilites
    staffs.remplir_questions(staff, saisie.questions)


@routeur.post(
    "/promotions/{promotion_id}/staffs",
    status_code=status.HTTP_201_CREATED,
    summary="Proposer un exposé ou un exercice",
)
async def proposer(
    promotion_id: UUID,
    saisie: SaisieCandidature,
    request: Request,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> StaffExposant:
    moi = await acces.membre(session, promotion_id, principal.id, verrou=True)
    if moi.promotion.genre == GenrePromotion.PACK:
        raise acces.introuvable("Groupe de staffs")
    en_attente = await session.scalar(
        select(func.count())
        .select_from(Staff)
        .where(Staff.auteur_id == moi.id, Staff.statut.in_(A_DECIDER))
    )
    if (en_attente or 0) >= CANDIDATURES_MAX:
        raise staffs.refus(f"Vous avez déjà {CANDIDATURES_MAX} sujets en attente de réponse")
    staff = Staff(
        promotion_id=promotion_id,
        auteur_id=moi.id,
        genre=saisie.genre,
        statut=StatutStaff.PROPOSE,
        questions=[],
        statut_questions=StatutQuestions.ABSENTES,
        exposants=await _coexposants(session, moi, saisie.avec),
    )
    _remplir(staff, saisie)
    session.add(staff)
    await session.commit()
    staff = await staffs.lire(session, staff.id)
    await _prevenir_gestion(
        session, request, staff, f"Nouveau sujet proposé pour les staffs : {staff.sujet}."
    )
    return _pour_exposant(staff, moi)


async def _le_mien(
    session: AsyncSession, staff_id: UUID, principal: Principal, *, auteur: bool = False
) -> tuple[Staff, Inscription]:
    staff = await staffs.lire(session, staff_id, verrou=True)
    moi = next(
        (e.inscription for e in staff.exposants if e.inscription.compte_id == principal.id), None
    )
    if moi is None or (auteur and staff.auteur_id != moi.id):
        raise acces.introuvable("Staff")
    await acces.membre(session, staff.promotion_id, principal.id)
    return staff, moi


@routeur.put("/staffs/{staff_id}", summary="Corriger ma proposition")
async def corriger(
    staff_id: UUID,
    saisie: SaisieCandidature,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> StaffExposant:
    staff, moi = await _le_mien(session, staff_id, principal, auteur=True)
    if staff.statut not in A_DECIDER:
        raise staffs.refus("L'équipe a déjà répondu : ce sujet ne se change plus ici")
    if saisie.genre != staff.genre:
        raise staffs.refus("Proposez plutôt un nouveau sujet")
    _remplir(staff, saisie)
    if saisie.avec:
        voulus = {e.inscription_id: e for e in await _coexposants(session, moi, saisie.avec)}
        gardes = [e for e in staff.exposants if e.inscription_id in voulus]
        deja = {e.inscription_id for e in gardes}
        staff.exposants = [*gardes, *(e for i, e in voulus.items() if i not in deja)]
    staff.statut = StatutStaff.PROPOSE
    await session.commit()
    return _pour_exposant(await staffs.lire(session, staff_id), moi)


@routeur.delete(
    "/staffs/{staff_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Retirer ma proposition, avant la réponse de l'équipe",
)
async def retirer(
    staff_id: UUID,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> None:
    staff, _ = await _le_mien(session, staff_id, principal, auteur=True)
    if staff.statut not in A_DECIDER:
        raise staffs.refus("L'équipe a déjà répondu : écrivez-lui si vous ne pouvez plus venir")
    await session.delete(staff)
    await session.commit()


@routeur.put("/staffs/{staff_id}/preparation", summary="Mon support et mes questions")
async def preparer(
    staff_id: UUID,
    saisie: SaisiePreparation,
    request: Request,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> StaffExposant:
    staff, moi = await _le_mien(session, staff_id, principal)
    if staff.statut != StatutStaff.RETENU:
        raise staffs.refus("La préparation s'ouvre quand l'équipe a retenu votre sujet")
    if staff.etape != Etape.ATTENTE:
        raise staffs.refus("La séance commence : plus rien ne se change")
    avant = staff.statut_questions
    staff.support = saisie.support
    staffs.remplir_questions(staff, saisie.questions)
    staffs.accorder_expose(staff)
    await session.commit()
    if staff.statut_questions == StatutQuestions.A_RELIRE and avant != StatutQuestions.A_RELIRE:
        reglages = parametres(request)
        adresse = f"{reglages.url_publique}/equipe/promotions/{staff.promotion_id}/staffs"
        texte = f"Un exercice de staff attend votre relecture : {staff.sujet}.\n{adresse}"
        await prevenir(reglages, [Message(c, texte) for c in await staffs.relecteurs(session)])
    return _pour_exposant(await staffs.lire(session, staff_id), moi)


@routeur.post("/staffs/{staff_id}/confirmation", summary="Je serai là")
async def confirmer(
    staff_id: UUID,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> StaffExposant:
    staff, moi = await _le_mien(session, staff_id, principal)
    if staff.statut != StatutStaff.RETENU or staff.etape == Etape.FINIE:
        raise staffs.refus("Ce staff n'est pas au programme")
    for exposant in staff.exposants:
        if exposant.inscription_id == moi.id:
            exposant.confirme_le = exposant.confirme_le or passage.maintenant()
    await session.commit()
    return _pour_exposant(staff, moi)


# --- L'équipe ---------------------------------------------------------------------------------


@routeur.get("/equipe/promotions/{promotion_id}/staffs", summary="Tous les staffs d'un groupe")
async def lister(
    promotion_id: UUID,
    principal: Principal = Depends(EQUIPE),
    session: AsyncSession = Depends(session_db),
) -> list[StaffEquipe]:
    await acces.promotion(session, promotion_id)
    liste = await session.scalars(
        select(Staff)
        .options(*staffs.FICHE)
        .where(Staff.promotion_id == promotion_id)
        .order_by(Staff.prevu_le.nulls_first(), Staff.cree_le)
    )
    return await _pour_equipe(session, list(liste), principal)


@routeur.post("/equipe/staffs/{staff_id}/decision", summary="Retenir, faire corriger ou refuser")
async def decider(
    staff_id: UUID,
    decision: DecisionStaff,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> StaffEquipe:
    staff = await staffs.lire(session, staff_id, verrou=True)
    if staff.statut not in A_DECIDER:
        raise staffs.refus("Une réponse a déjà été donnée à ce sujet")
    if decision.statut == StatutStaff.RETENU and decision.prevu_le:
        await staffs.fixer_date(session, staff, decision.prevu_le)
    staff.statut, staff.motif, staff.decide_par = decision.statut, decision.motif, principal.id
    _tracer(session, request, principal, "staff.decide", staff)
    await session.commit()
    if decision.statut == StatutStaff.RETENU:
        texte = f"Votre sujet est retenu : {staff.sujet}, le {staff.prevu_le:%d/%m à %H:%M}."
        if staff.genre == GenreStaff.EXPOSE:
            texte += f"\n\n{MODELE}"
    elif decision.statut == StatutStaff.A_CORRIGER:
        texte = f"Votre sujet « {staff.sujet} » est à corriger : {staff.motif}"
    else:
        texte = f"Votre sujet « {staff.sujet} » n'est pas retenu cette fois : {staff.motif}"
    await _prevenir_exposants(request, staff, texte)
    return await _un_pour_equipe(session, staff_id, principal)


def _exiger_avant_seance(staff: Staff) -> None:
    if staff.statut != StatutStaff.RETENU:
        raise staffs.refus("Ce staff n'est pas au programme")
    if staff.etape in staffs.EN_SEANCE:
        raise staffs.refus("La séance est en cours : arrêtez-la d'abord")


@routeur.put("/equipe/staffs/{staff_id}/date", summary="Changer la date")
async def reporter(
    staff_id: UUID,
    demande: DateStaff,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> StaffEquipe:
    staff = await staffs.lire(session, staff_id, verrou=True)
    _exiger_avant_seance(staff)
    await staffs.fixer_date(session, staff, demande.prevu_le)
    _tracer(session, request, principal, "staff.reporte", staff)
    await session.commit()
    quand = f"{staff.prevu_le:%d/%m à %H:%M}"
    await _prevenir_exposants(
        request, staff, f"Votre staff « {staff.sujet} » change de date : le {quand}."
    )
    return await _un_pour_equipe(session, staff_id, principal)


@routeur.post("/equipe/staffs/{staff_id}/annulation", summary="Retirer du programme")
async def annuler(
    staff_id: UUID,
    demande: AnnulationStaff,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> StaffEquipe:
    staff = await staffs.lire(session, staff_id, verrou=True)
    _exiger_avant_seance(staff)
    staff.statut, staff.motif, staff.etape = StatutStaff.ANNULE, demande.motif, Etape.FINIE
    if staff.expose is not None:
        await session.delete(staff.expose)
    _tracer(session, request, principal, "staff.annule", staff)
    await session.commit()
    await _prevenir_exposants(
        request, staff, f"Votre staff « {staff.sujet} » est annulé : {staff.motif}"
    )
    return await _un_pour_equipe(session, staff_id, principal)


@routeur.post("/equipe/staffs/{staff_id}/confirmation", summary="L'exposant m'a dit oui")
async def confirmer_pour_lui(
    staff_id: UUID,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> StaffEquipe:
    staff = await staffs.lire(session, staff_id, verrou=True)
    _exiger_avant_seance(staff)
    for exposant in staff.exposants:
        exposant.confirme_le = exposant.confirme_le or passage.maintenant()
    _tracer(session, request, principal, "staff.confirme", staff)
    await session.commit()
    return await _un_pour_equipe(session, staff_id, principal)


@routeur.post("/equipe/staffs/{staff_id}/relecture", summary="Valider l'exercice ou le renvoyer")
async def relire(
    staff_id: UUID,
    avis: RelectureStaff,
    request: Request,
    principal: Principal = Depends(RELECTURE),
    session: AsyncSession = Depends(session_db),
) -> StaffEquipe:
    staff = await staffs.lire(session, staff_id, verrou=True)
    if staff.statut_questions != StatutQuestions.A_RELIRE:
        raise staffs.refus("Cet exercice n'attend pas de relecture")
    if avis.valide:
        staff.statut_questions, staff.motif_questions = StatutQuestions.RELUES, ""
        staff.relue_par, staff.relue_le = principal.nom[:120], passage.maintenant()
        texte = f"L'exercice de votre staff « {staff.sujet} » est validé."
    else:
        staff.statut_questions, staff.motif_questions = StatutQuestions.A_CORRIGER, avis.motif
        texte = f"L'exercice de votre staff « {staff.sujet} » est à corriger : {avis.motif}"
    _tracer(session, request, principal, "staff.relu", staff)
    await session.commit()
    await _prevenir_exposants(request, staff, texte)
    return await _un_pour_equipe(session, staff_id, principal)


@routeur.post("/equipe/staffs/{staff_id}/conduite", summary="Étape suivante, 2 minutes, arrêt")
async def conduire(
    staff_id: UUID,
    demande: GesteStaff,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> StaffEquipe:
    """Le bot applique ce geste à son prochain passage, quelques secondes après."""
    staff = await staffs.lire(session, staff_id, verrou=True)
    instant = passage.maintenant()
    if staff.statut != StatutStaff.RETENU or staff.etape not in (Etape.ANNONCE, *staffs.EN_SEANCE):
        raise staffs.refus("La séance n'est pas en cours")
    if demande.geste == "prolonger":
        if staff.etape == Etape.ANNONCE:
            raise staffs.refus("La séance n'a pas commencé : changez plutôt sa date")
        staff.fin_etape_le = max(staff.fin_etape_le or instant, instant) + conduite.RALLONGE
    elif demande.geste == "suivant":
        staff.fin_etape_le = instant
        if staff.etape == Etape.ANNONCE:  # commencer avant l'heure vaut confirmation
            for exposant in staff.exposants:
                exposant.confirme_le = exposant.confirme_le or instant
    elif staff.etape == Etape.ANNONCE:
        raise staffs.refus("La séance n'a pas commencé : changez sa date ou annulez-la")
    else:
        if staff.etape == Etape.CORRECTION:  # l'exercice est fait : chacun reçoit son résultat
            staff.rang = len(staff.questions)
        else:
            staff.etape = Etape.ARRET
        staff.fin_etape_le = instant
    _tracer(session, request, principal, f"staff.{demande.geste}", staff)
    await session.commit()
    return await _un_pour_equipe(session, staff_id, principal)
