"""Les exemples de la simulation (socle.simulation) : une clinique et une maternité clientes, deux
partenaires de lavage, du linge à chaque étape, une facture. Noms, numéros et tarifs sont inventés.
"""

from datetime import UTC, date, datetime, timedelta
from typing import Any

from sqlalchemy import update

from prestations import cles
from prestations.etats import Formule, ModeTarif, StatutContrat, TypePartenaire
from prestations.linge import Service, TypeStructure
from prestations.models import (
    Base,
    Collecte,
    Contrat,
    Demande,
    MembreEquipe,
    Partenaire,
    Reglages,
)
from socle.personnages import CLE_PARTENAIRE, CLE_STRUCTURE, identifiant, personnage
from socle.simulation import Exemples, Graine, numero_fictif

TARIFS = {"blouse": 500, "tunique": 450, "pantalon": 450, "drap": 700, "taie": 250}
COUTS = {"blouse": 300, "tunique": 250, "pantalon": 250, "drap": 400, "taie": 150}
LINGE = {"blouse": 20, "drap": 12, "taie": 12}


def mois_dernier(aujourdhui: date) -> date:
    """Le 10 du mois dernier."""
    return (aujourdhui.replace(day=1) - timedelta(days=1)).replace(day=10)


async def remplir(graine: Graine) -> None:
    aujourdhui = datetime.now(UTC).date()
    ancien = mois_dernier(aujourdhui)
    debut = ancien.replace(day=1)
    pressing = Partenaire(
        id=identifiant("prestations", "pressing"),
        nom="Pressing Exemple",
        type=TypePartenaire.PRESSING,
        contact="Responsable Exemple",
        telephone=numero_fictif(1),
        quartier="Quartier Exemple, Bamako",
        delai_jours=2,
        mode_tarif=ModeTarif.PIECE,
        tarifs=COUTS,
        empreinte_cle=cles.empreinte(CLE_PARTENAIRE),
        notes="Partenaire inventé, tarifs d'exemple.",
    )
    blanchisserie = Partenaire(
        id=identifiant("prestations", "blanchisserie"),
        nom="Blanchisserie Exemple",
        type=TypePartenaire.BLANCHISSERIE,
        contact="Responsable Exemple",
        telephone=numero_fictif(2),
        quartier="Zone Exemple, Bamako",
        delai_jours=1,
        capacite_pieces_jour=400,
        mode_tarif=ModeTarif.KG,
        tarif_kg=600,
        notes="Partenaire inventé, tarif d'exemple.",
    )
    clinique = Contrat(
        id=identifiant("prestations", "clinique"),
        service=Service.ENTRETIEN_LINGE,
        statut=StatutContrat.ACTIF,
        structure="Clinique Exemple",
        type_structure=TypeStructure.CLINIQUE,
        contact="Surveillante Exemple",
        telephone=numero_fictif(3),
        adresse="Rue Exemple, porte 1 : entrée du personnel",
        partenaire_id=pressing.id,
        # Tous les jours : la tournée de l'agent n'est jamais vide.
        jours_collecte=[1, 2, 3, 4, 5, 6, 7],
        calendrier_depuis=aujourdhui,
        delai_retour_jours=2,
        formule=Formule.PIECE,
        tarifs=TARIFS,
        debut_le=debut,
        empreinte_cle_suivi=cles.empreinte(CLE_STRUCTURE),
        notes="Contrat inventé.",
    )
    maternite = Contrat(
        id=identifiant("prestations", "maternite"),
        service=Service.ENTRETIEN_LINGE,
        statut=StatutContrat.ACTIF,
        structure="Maternité Exemple",
        type_structure=TypeStructure.MATERNITE,
        contact="Major Exemple",
        telephone=numero_fictif(4),
        adresse="Avenue Exemple, bâtiment B",
        partenaire_id=blanchisserie.id,
        jours_collecte=[1, 2, 3, 4, 5, 6, 7],
        calendrier_depuis=aujourdhui,
        delai_retour_jours=2,
        formule=Formule.FORFAIT,
        forfait_mensuel=150_000,
        pieces_incluses=600,
        prix_piece_supplementaire=300,
        debut_le=debut,
        notes="Contrat inventé.",
    )
    gestion, agent = personnage("prestations", "gestion"), personnage("prestations", "agent")
    assert gestion is not None and agent is not None

    async with graine.session() as session:
        session.add(
            Reglages(
                id=1,
                coordonnees="Yasal Santé (simulation)",
                mentions_legales="Facture d'exemple, sans valeur.",
                regle_pieces_perdues="Exemple : une pièce perdue est remboursée.",
            )
        )
        session.add_all([pressing, blanchisserie])
        await session.flush()
        session.add(clinique)  # la première, pour porter le numéro CT-101
        await session.flush()
        session.add(maternite)
        session.add_all(
            [
                Demande(
                    service=Service.ENTRETIEN_LINGE,
                    structure="Cabinet Exemple",
                    type_structure=TypeStructure.CABINET,
                    contact="Secrétaire Exemple",
                    telephone=numero_fictif(5),
                    quartier="Quartier Exemple, Bamako",
                    volumes={"blouse": 15, "serviette": 20},
                    collectes_par_semaine=1,
                    message="Demande inventée pour la simulation.",
                ),
                MembreEquipe(compte_id=gestion.id, nom=gestion.nom, telephone=gestion.telephone,
                             role="prestations:admin"),
                MembreEquipe(compte_id=agent.id, nom=agent.nom, telephone=agent.telephone,
                             role="prestations:terrain"),
            ]
        )  # fmt: skip

    async def etape(reference: str, quoi: str, **corps: Any) -> None:
        await graine.appeler("agent", "POST", f"/api/v1/collectes/{reference}/{quoi}", json=corps)

    async def enlever(
        contrat: Contrat, quantites: dict[str, int], jour: date = aujourdhui
    ) -> dict[str, Any]:
        bon: dict[str, Any] = await graine.appeler(
            "agent",
            "POST",
            "/api/v1/collectes",
            json={
                "contrat_id": str(contrat.id),
                "jour": jour.isoformat(),
                "lignes": [{"article": a, "quantite": n} for a, n in quantites.items()],
                "sacs": 2,
                "remis_par": "Surveillante Exemple",
            },
        )
        return bon

    # Une collecte de chaque étape : rendue le mois dernier (facturée), chez le partenaire, prête.
    jours = [ancien, aujourdhui - timedelta(days=2), aujourdhui - timedelta(days=1)]
    bons = [(await enlever(clinique, LINGE, jour))["reference"] for jour in jours]
    for bon in bons:
        await etape(bon, "depot")
    await etape(
        bons[0], "retour", recu_par="Lingère Exemple",
        lignes=[{"article": a, "quantite": n} for a, n in LINGE.items()],
    )  # fmt: skip
    await etape(bons[1], "prete")
    # L'API date ces étapes de maintenant ; la première a eu lieu le mois dernier.
    alors = datetime(ancien.year, ancien.month, ancien.day, 9, tzinfo=UTC)
    async with graine.session() as session:
        await session.execute(
            update(Collecte)
            .where(Collecte.numero == int(bons[0].rpartition("-")[2]))
            .values(enlevee_le=alors, deposee_le=alors, rendue_le=alors + timedelta(days=2))
        )
    await graine.appeler("gestion", "POST", f"/api/v1/admin/releves/{ancien:%Y-%m}/envoi", json={})


EXEMPLES = Exemples(outil="prestations", metadata=Base.metadata, remplir=remplir)
