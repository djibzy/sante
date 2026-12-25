"""Les moyens d'une campagne, en totaux : budget par poste, partenariats, trésorerie.

Tout est en FCFA, en entiers. Ce sont des montants déclarés : l'outil ne paie rien et n'encaisse
rien. La trésorerie est la différence entre ce qui est noté reçu des partenaires et ce qui est
noté payé.
"""

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from campagnes import vues
from campagnes.comptages import Cumul, composer
from campagnes.models import Activite, Campagne, LigneBudget, Partenariat, Structure
from campagnes.referentiel import (
    LIBELLES_PARTENARIAT,
    LIBELLES_POSTE,
    LIBELLES_SUIVI_PARTENARIAT,
    NatureActivite,
    NaturePartenariat,
    PosteBudget,
    StatutActivite,
    StatutPartenariat,
)

NOTE = (
    "Montants déclarés par la direction, en FCFA. L'outil ne paie rien et n'encaisse rien ; "
    "les pièces comptables restent dans votre comptabilité."
)


async def budget(session: AsyncSession, campagne: Campagne) -> list[LigneBudget]:
    return list(
        await session.scalars(
            select(LigneBudget)
            .where(LigneBudget.campagne_id == campagne.id)
            .order_by(LigneBudget.position, LigneBudget.id)
        )
    )


async def partenariats(
    session: AsyncSession, campagne: Campagne
) -> list[tuple[Partenariat, Structure]]:
    lignes = await session.execute(
        select(Partenariat, Structure)
        .join(Structure, Structure.id == Partenariat.structure_id)
        .where(Partenariat.campagne_id == campagne.id)
        .order_by(Partenariat.id)
    )
    return [(p, s) for p, s in lignes]


async def cout_par_participation(
    session: AsyncSession, campagne: Campagne, paye: int
) -> dict[str, Any]:
    """Ce qui est payé, divisé par les participations relevées sur le terrain. Quand le total
    des participations n'est qu'un minimum connu, le coût est un maximum : « au plus »."""
    observe = Cumul()
    for valeur, petit in await session.execute(
        select(Activite.observe, Activite.observe_petit).where(
            Activite.campagne_id == campagne.id,
            Activite.nature == NatureActivite.TERRAIN,
            Activite.statut == StatutActivite.REALISEE,
        )
    ):
        observe.ajouter(composer(valeur, petit))
    if not paye or not observe.somme:
        return {"valeur": None, "exact": False}
    # Arrondi au franc supérieur : jamais un coût annoncé plus bas qu'il n'est.
    return {"valeur": -(-paye // observe.somme), "exact": observe.vue()["exact"]}


async def tableau(session: AsyncSession, campagne: Campagne) -> dict[str, Any]:
    postes = await budget(session, campagne)
    soutiens = await partenariats(session, campagne)
    prevu = sum(ligne.prevu for ligne in postes)
    engage = sum(ligne.engage for ligne in postes)
    paye = sum(ligne.paye for ligne in postes)
    # Un soutien refusé ne compte plus dans ce qui est demandé ou promis.
    vivants = [p for p, _ in soutiens if p.statut != StatutPartenariat.REFUSE]
    demande = sum(p.montant_demande or 0 for p in vivants)
    promis = sum(p.montant_promis or 0 for p in vivants)
    recu = sum(p.montant_recu or 0 for p in vivants)
    return {
        "budget": {
            "lignes": [vues.ligne_budget(ligne) for ligne in postes],
            "totaux": {
                "prevu": prevu,
                "engage": engage,
                "paye": paye,
                "reste_a_engager": max(prevu - engage, 0),
                "reste_a_payer": max(engage - paye, 0),
                "depassement": max(engage - prevu, 0),
            },
            "categories": [{"cle": c.value, "libelle": LIBELLES_POSTE[c]} for c in PosteBudget],
        },
        "partenariats": {
            "lignes": [vues.partenariat(p, s) for p, s in soutiens],
            "totaux": {"demande": demande, "promis": promis, "recu": recu},
            "natures": [
                {"cle": n.value, "libelle": LIBELLES_PARTENARIAT[n]} for n in NaturePartenariat
            ],
            "statuts": [
                {"cle": s.value, "libelle": LIBELLES_SUIVI_PARTENARIAT[s]}
                for s in StatutPartenariat
            ],
        },
        # Ce qui est financé (promis ou reçu) face à ce qui est prévu ; ce qui reste en caisse.
        "financement": {
            "prevu": prevu,
            "couvert": max(promis, recu),
            "a_trouver": max(prevu - max(promis, recu), 0),
            "recu": recu,
            "paye": paye,
            "solde": recu - paye,
            "cout_par_participation": await cout_par_participation(session, campagne, paye),
        },
        "note": NOTE,
    }
