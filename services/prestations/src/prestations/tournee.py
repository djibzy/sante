"""La tournée d'un jour : les structures à visiter (calendrier des contrats et collectes
ponctuelles), le linge enlevé à déposer chez les partenaires, le linge propre à rendre.

Rien n'est planifié d'avance en base : un passage du calendrier sans collecte enregistrée est
simplement « à enlever ». Changer les jours d'un contrat change donc les tournées à venir, sans
rien à supprimer.

Un passage resté sans suite se retrouve dans la tournée d'aujourd'hui (« passages non faits »)
jusqu'à ce qu'il soit rattrapé, ou noté « rien à collecter ».
"""

from datetime import date, timedelta
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from prestations import acces, calendrier, contrats, feries
from prestations.etats import StatutCollecte, StatutContrat
from prestations.models import Collecte, Contrat
from prestations.schemas import ContratResume, Passage, PassageOublie, Tournee
from prestations.vues import collecte_vue, contrat_resume

OUBLIS_JOURS = 30  # au-delà, un passage manqué ne se rattrape plus


def _rang(contrat: Contrat) -> tuple[bool, int, str]:
    """L'ordre de la route choisi par l'équipe ; sans ordre, après les autres, par nom."""
    ordre = contrat.ordre_tournee
    return ordre is None, ordre or 0, contrat.structure.lower()


async def contrats_actifs(session: AsyncSession) -> list[ContratResume]:
    """Pour prévoir une collecte : les structures sous contrat, par nom."""
    trouves = await session.scalars(
        select(Contrat)
        .options(*acces.CHARGEMENT_CONTRAT)
        .where(Contrat.statut == StatutContrat.ACTIF)
        .order_by(Contrat.structure)
    )
    return [contrat_resume(c) for c in trouves]


async def ranger(session: AsyncSession, identifiants: list[UUID]) -> None:
    """Range les structures d'un jour dans l'ordre donné. Elles se partagent les places qu'elles
    avaient déjà : l'ordre des autres jours ne bouge pas."""
    actifs = sorted(
        await session.scalars(
            select(Contrat).where(Contrat.statut == StatutContrat.ACTIF).with_for_update()
        ),
        key=_rang,
    )
    par_id = {c.id: c for c in actifs}
    ranges = iter([par_id[i] for i in dict.fromkeys(identifiants) if i in par_id])
    deplaces = set(identifiants)
    for place, contrat in enumerate(actifs):
        (next(ranges) if contrat.id in deplaces else contrat).ordre_tournee = place
    await session.commit()


async def passages_oublies(session: AsyncSession, aujourd_hui: date) -> list[PassageOublie]:
    depuis = aujourd_hui - timedelta(days=OUBLIS_JOURS)
    suivis = list(
        await session.scalars(
            select(Contrat)
            .options(*acces.CHARGEMENT_CONTRAT)
            .where(
                Contrat.statut != StatutContrat.TERMINE,
                Contrat.debut_le < aujourd_hui,
                or_(Contrat.fin_le.is_(None), Contrat.fin_le >= depuis),
            )
        )
    )
    par_id = {c.id: c for c in suivis}
    collectes = (
        await session.execute(
            select(Collecte.contrat_id, Collecte.prevue_le, Collecte.statut).where(
                Collecte.contrat_id.in_(par_id),
                Collecte.prevue_le >= depuis,
                Collecte.prevue_le < aujourd_hui,
            )
        )
    ).all()
    notes = {(contrat_id, jour) for contrat_id, jour, _ in collectes}
    chomes = await feries.entre(session, depuis, aujourd_hui)
    suspensions = await contrats.suspensions(session, par_id.keys())
    oublies = {
        (jour, contrat_id)
        for contrat_id, jour, statut in collectes
        if statut == StatutCollecte.PREVUE
    }
    for contrat in suivis:
        premier = max(depuis, contrat.debut_le, contrat.calendrier_depuis or contrat.debut_le)
        for n in range((aujourd_hui - premier).days):
            jour = premier + timedelta(days=n)
            if (
                jour.isoweekday() in contrat.jours_collecte
                and (contrat.fin_le is None or jour <= contrat.fin_le)
                and jour not in chomes
                and (contrat.id, jour) not in notes
                and not contrats.suspendu_le(jour, suspensions.get(contrat.id, []))
            ):
                oublies.add((jour, contrat.id))
    return [
        PassageOublie(
            contrat=contrat_resume(par_id[contrat_id]),
            jour=jour,
            libelle_jour=calendrier.date_longue(jour),
        )
        for jour, contrat_id in sorted(oublies, key=lambda o: (o[0], _rang(par_id[o[1]])))
    ]


async def tournee(session: AsyncSession, jour: date) -> Tournee:
    au_calendrier = list(
        await session.scalars(
            select(Contrat)
            .options(*acces.CHARGEMENT_CONTRAT)
            .where(
                Contrat.statut == StatutContrat.ACTIF,
                Contrat.debut_le <= jour,
                or_(Contrat.fin_le.is_(None), Contrat.fin_le >= jour),
                Contrat.jours_collecte.contains([jour.isoweekday()]),
            )
        )
    )
    du_jour = list(
        await session.scalars(
            acces.requete_collectes()
            .where(Collecte.prevue_le == jour)
            .order_by(Collecte.statut == StatutCollecte.ANNULEE, Collecte.numero)
        )
    )
    # Pour chaque contrat, la collecte qui compte : la non annulée d'abord.
    par_contrat: dict[UUID, Collecte] = {}
    for collecte in du_jour:
        par_contrat.setdefault(collecte.contrat_id, collecte)
    prevus = {contrat.id for contrat in au_calendrier}
    arrets = [*au_calendrier, *(c.contrat for i, c in par_contrat.items() if i not in prevus)]
    a_deposer = await session.scalars(
        acces.requete_collectes()
        .where(Collecte.statut == StatutCollecte.ENLEVEE, Collecte.prevue_le <= jour)
        .order_by(Collecte.prevue_le, Collecte.numero)
    )
    a_rendre = await session.scalars(
        acces.requete_collectes()
        .where(
            Collecte.statut.in_([StatutCollecte.CHEZ_PARTENAIRE, StatutCollecte.PRETE]),
            Collecte.retour_prevu_le <= jour,
        )
        .order_by(Collecte.retour_prevu_le, Collecte.numero)
    )
    return Tournee(
        jour=jour,
        libelle_jour=calendrier.date_longue(jour),
        ferie=(await feries.entre(session, jour, jour)).get(jour),
        oublies=await passages_oublies(session, jour) if jour == calendrier.aujourd_hui() else [],
        passages=[
            Passage(
                contrat=contrat_resume(contrat),
                collecte=collecte_vue(par_contrat[contrat.id], jour)
                if contrat.id in par_contrat
                else None,
                au_calendrier=contrat.id in prevus,
            )
            for contrat in sorted(arrets, key=_rang)
        ],
        a_deposer=[collecte_vue(c, jour) for c in a_deposer],
        a_rendre=[collecte_vue(c, jour) for c in a_rendre],
    )
