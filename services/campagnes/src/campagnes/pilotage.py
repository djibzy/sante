"""Le pilotage d'une campagne : son plan d'action, ses risques, et ce qui attend une décision.

Le plan type suit les étapes d'une campagne de communication pour la santé (analyse, stratégie,
création et pré-test, mise en œuvre et suivi, évaluation) : une proposition que la direction
corrige, jamais une obligation. Le jeu type d'indicateurs ne contient que ce que la campagne
fait elle-même ; aucun indicateur de santé n'est proposé.
"""

from datetime import timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from campagnes import diffusion, horloge, vues
from campagnes.models import (
    Action,
    Activite,
    Campagne,
    Contenu,
    DemandeAcces,
    Indicateur,
    LigneBudget,
    Partenariat,
    ReleveDigital,
    Risque,
    Signalement,
)
from campagnes.referentiel import (
    ACTIONS_OUVERTES,
    PARTENARIATS_OUVERTS,
    Autorisation,
    Calcul,
    ModeCumul,
    Niveau,
    Phase,
    StatutAction,
    StatutActivite,
    StatutContenu,
    StatutDemande,
    StatutPartenariat,
    StatutReleve,
    StatutRisque,
    StatutSignalement,
)

# (étape, action, repère, jours depuis le repère, rang de l'action attendue avant celle-ci)
PLAN_TYPE: tuple[tuple[Phase, str, str, int, int | None], ...] = (
    (Phase.ANALYSE, "Décrire la situation de départ et citer ses sources", "debut", -28, None),
    (Phase.ANALYSE, "Préciser le public, l'objectif et le changement attendu", "debut", -28, 0),
    (Phase.STRATEGIE, "Choisir les canaux, les lieux et les dates", "debut", -21, 1),
    (Phase.STRATEGIE, "Fixer les indicateurs et leurs cibles", "debut", -21, 1),
    (Phase.STRATEGIE, "Établir le budget et solliciter les partenaires", "debut", -21, 2),
    (Phase.STRATEGIE, "Recenser les risques et prévoir les parades", "debut", -21, None),
    (
        Phase.CREATION,
        "Rédiger les messages et les faire relire par le professionnel désigné",
        "debut",
        -14,
        1,
    ),
    (
        Phase.CREATION,
        "Essayer les messages auprès de quelques personnes du public",
        "debut",
        -10,
        6,
    ),
    (Phase.CREATION, "Produire les supports : visuels, scripts, fiches", "debut", -7, 7),
    (
        Phase.MISE_EN_OEUVRE,
        "Recruter les bénévoles et recueillir leur accord à la charte",
        "debut",
        -14,
        None,
    ),
    (Phase.MISE_EN_OEUVRE, "Former les bénévoles", "debut", -3, 9),
    (Phase.MISE_EN_OEUVRE, "Obtenir l'autorisation de chaque lieu", "debut", -7, 2),
    (Phase.MISE_EN_OEUVRE, "Lancer la campagne et publier le premier plan digital", "debut", 0, 6),
    (
        Phase.MISE_EN_OEUVRE,
        "Faire le point chaque semaine : indicateurs, blocages, signalements",
        "fin",
        0,
        12,
    ),
    (Phase.EVALUATION, "Recueillir l'avis des bénévoles", "fin", 0, None),
    (Phase.EVALUATION, "Rédiger le bilan, les leçons et les suites à donner", "fin", 14, None),
    (
        Phase.EVALUATION,
        "Remercier bénévoles et partenaires, remettre les attestations",
        "fin",
        14,
        None,
    ),
)

# Ce que la campagne produit elle-même. Les deux derniers se saisissent depuis les statistiques
# du compte officiel ; les autres se calculent.
JEU_TYPE: tuple[dict[str, Any], ...] = (
    {
        "libelle": "Publications diffusées",
        "definition": "Contenus de la campagne passés à « Publié », à leur date de diffusion.",
        "source": "Calendrier des publications",
        "calcul": Calcul.CONTENUS_PUBLIES,
    },
    {
        "libelle": "Directs tenus",
        "definition": "Directs en ligne notés « Réalisés ».",
        "source": "Activités de nature « direct »",
        "calcul": Calcul.DIRECTS_TENUS,
    },
    {
        "libelle": "Séances de proximité tenues",
        "definition": "Séances de terrain notées « Réalisées ».",
        "source": "Activités de terrain",
        "calcul": Calcul.SEANCES_TENUES,
    },
    {
        "libelle": "Participations de proximité",
        "definition": "Participations comptées aux séances de terrain ; une personne venue "
        "deux fois compte deux fois.",
        "source": "Feuilles de comptage des séances",
        "calcul": Calcul.PARTICIPATIONS,
        "personnes": True,
    },
    {
        "libelle": "Bénévoles formés",
        "definition": "Bénévoles notés présents à une formation au moins.",
        "source": "Feuilles de présence des formations",
        "calcul": Calcul.BENEVOLES_FORMES,
        "niveau": Niveau.ACTIVITES,
    },
    {
        "libelle": "Portée du compte officiel",
        "definition": "Comptes touchés dans la semaine par les publications du compte "
        "officiel. Ce ne sont pas des personnes différentes.",
        "source": "Statistiques du réseau, relevées chaque lundi",
        "calcul": Calcul.SAISIE,
    },
    {
        "libelle": "Clics vers les services",
        "definition": "Clics sur les liens de la campagne vers les lieux et services indiqués.",
        "source": "Statistiques de liens",
        "calcul": Calcul.SAISIE,
        "niveau": Niveau.EFFETS,
    },
)


async def proposer_le_plan(session: AsyncSession, campagne: Campagne) -> list[Action]:
    """Crée les actions du plan type, datées d'après le début et la fin de la campagne quand
    ils sont connus. L'appelant a vérifié que la campagne n'avait encore aucune action."""
    reperes = {"debut": campagne.debut_le, "fin": campagne.fin_le}
    actions: list[Action] = []
    for position, (phase, titre, repere, jours, _) in enumerate(PLAN_TYPE, start=1):
        base = reperes[repere]
        actions.append(
            Action(
                campagne_id=campagne.id,
                position=position,
                titre=titre,
                phase=phase,
                echeance=base + timedelta(days=jours) if base else None,
            )
        )
    session.add_all(actions)
    await session.flush()
    for action, (*_, attendue) in zip(actions, PLAN_TYPE, strict=True):
        if attendue is not None:
            action.depend_de = actions[attendue].id
    return actions


async def proposer_les_indicateurs(session: AsyncSession, campagne: Campagne) -> list[Indicateur]:
    indicateurs = [
        Indicateur(
            campagne_id=campagne.id,
            position=position,
            code=f"I{position}",
            libelle=modele["libelle"],
            definition=modele["definition"],
            source=modele["source"],
            niveau=modele.get("niveau", Niveau.REALISATIONS),
            calcul=modele["calcul"],
            cumul=ModeCumul.SOMME,
            personnes=modele.get("personnes", False),
        )
        for position, modele in enumerate(JEU_TYPE, start=1)
    ]
    session.add_all(indicateurs)
    await session.flush()
    return indicateurs


async def _nombre(session: AsyncSession, modele: Any, *conditions: Any) -> int:
    return await session.scalar(select(func.count()).select_from(modele).where(*conditions)) or 0


async def a_traiter(session: AsyncSession, campagne: Campagne) -> dict[str, Any]:
    """Le point du jour : ce qui est en retard, bloqué ou attend une décision. Des nombres et
    des titres ; aucun nom de bénévole."""
    aujourd_hui = horloge.aujourd_hui()
    actions = list(
        await session.scalars(
            select(Action)
            .where(Action.campagne_id == campagne.id)
            .order_by(Action.echeance.nulls_last(), Action.position)
        )
    )
    titres = {a.id: a.titre for a in actions}
    ouvertes = [a for a in actions if a.statut in ACTIONS_OUVERTES]
    en_retard = [
        a
        for a in ouvertes
        if a.echeance and a.echeance < aujourd_hui and a.statut != StatutAction.BLOQUEE
    ]
    bloquees = [a for a in ouvertes if a.statut == StatutAction.BLOQUEE]
    proches = aujourd_hui + timedelta(days=7)
    activites = list(
        await session.scalars(
            select(Activite)
            .where(
                Activite.campagne_id == campagne.id,
                Activite.statut.in_([StatutActivite.A_PREPARER, StatutActivite.CONFIRMEE]),
                Activite.jour.is_not(None),
                Activite.jour <= proches,
            )
            .order_by(Activite.jour)
        )
    )
    attendues = (Autorisation.A_DEMANDER, Autorisation.DEMANDEE)
    publies = (await diffusion.lire(session, [campagne])).jours
    return {
        "actions": {
            "nombre": len(actions),
            "faites": sum(1 for a in actions if a.statut == StatutAction.FAITE),
            "en_retard": [vues.action(a, titres) for a in en_retard[:10]],
            "nombre_en_retard": len(en_retard),
            "bloquees": [vues.action(a, titres) for a in bloquees[:10]],
        },
        "activites": {
            # Dans les sept jours (ou déjà passées) et pas encore prêtes.
            "a_preparer": [
                vues.activite(a) for a in activites if a.statut == StatutActivite.A_PREPARER
            ][:10],
            "sans_autorisation": [
                vues.activite(a) for a in activites if a.autorisation in attendues
            ][:10],
        },
        "contenus": {
            "a_valider": await _nombre(
                session,
                Contenu,
                Contenu.campagne_id == campagne.id,
                Contenu.statut == StatutContenu.A_VALIDER,
            ),
            # Prévus à une date passée et toujours pas publiés.
            "en_retard": await _nombre(
                session,
                Contenu,
                Contenu.campagne_id == campagne.id,
                Contenu.id.not_in(publies),
                Contenu.prevu_le < aujourd_hui,
            ),
        },
        "signalements": await _nombre(
            session,
            Signalement,
            Signalement.campagne_id == campagne.id,
            Signalement.statut != StatutSignalement.CLOS,
        ),
        "demandes": await _nombre(
            session,
            DemandeAcces,
            DemandeAcces.campagne_id == campagne.id,
            DemandeAcces.statut == StatutDemande.EN_ATTENTE,
        ),
        "releves": await _nombre(
            session,
            ReleveDigital,
            ReleveDigital.campagne_id == campagne.id,
            ReleveDigital.statut == StatutReleve.SOUMIS,
        ),
        "risques": await _nombre(
            session,
            Risque,
            Risque.campagne_id == campagne.id,
            Risque.statut == StatutRisque.OUVERT,
        ),
        "moyens": {
            # Une prochaine action dont la date est passée, pour un soutien pas encore reçu.
            "partenaires_a_relancer": await _nombre(
                session,
                Partenariat,
                Partenariat.campagne_id == campagne.id,
                Partenariat.statut.in_(PARTENARIATS_OUVERTS),
                Partenariat.echeance < aujourd_hui,
            ),
            # Un soutien reçu dont la contrepartie promise n'est pas encore rendue.
            "contreparties_dues": await _nombre(
                session,
                Partenariat,
                Partenariat.campagne_id == campagne.id,
                Partenariat.statut == StatutPartenariat.RECU,
                Partenariat.contrepartie != "",
                Partenariat.contrepartie_rendue.is_(False),
            ),
            "postes_depasses": await _nombre(
                session,
                LigneBudget,
                LigneBudget.campagne_id == campagne.id,
                LigneBudget.engage > LigneBudget.prevu,
            ),
        },
    }
