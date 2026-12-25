"""L'export d'une campagne : une archive ZIP de tout ce qui n'est pas nominatif.

Cadrage, activités, contenus, plans digitaux, plan d'action, risques, indicateurs, budget,
partenariats, bilan, rapport, et les fichiers de la campagne s'ils ne pèsent pas trop. Aucune
fiche de bénévole, aucune mission nommée, aucun relevé : ces données ont leur durée de
conservation, et une copie exportée y échapperait.
"""

import json
import zipfile
from dataclasses import dataclass
from datetime import date
from io import BytesIO
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from campagnes import bilans, diffusion, documents, fichiers, horloge, indicateurs, moyens, vues
from campagnes.config import ParametresCampagnes
from campagnes.models import (
    Action,
    Activite,
    Campagne,
    Contenu,
    Fichier,
    OffreDigitale,
    PlanDigital,
    Risque,
    Structure,
)
from socle.tableurs import en_csv

LISEZ_MOI = """Export de la campagne {reference} – {nom}
Édité le {jour} par {emetteur}.

Cette archive contient ce qui décrit la campagne et ses résultats en totaux :

  campagne.json        le cadrage, les accords, l'évaluation
  activites.csv        les activités (séances, formations, directs) et leurs comptages
  contenus.csv         les contenus, leur version validée, leur calendrier
  plans-digitaux.json  les plans des missions digitales et leurs offres
  actions.csv          le plan d'action
  risques.csv          les risques et leurs parades
  indicateurs.csv      les indicateurs, semaine par semaine
  budget.csv           le budget par poste (FCFA)
  partenariats.csv     les partenariats (FCFA)
  bilan.json           le bilan complet
  rapport.pdf          le rapport de campagne
  fichiers.csv         la liste des fichiers de la campagne, avec leur empreinte SHA-256
  fichiers/            {fichiers}

Elle ne contient aucune fiche de bénévole, aucune mission nommée, aucun relevé individuel,
aucun signalement : ces données s'effacent à la fin de leur durée de conservation et ne
sortent pas de l'outil. Elle ne contient aucune information de santé.

Les fichiers CSV s'ouvrent dans un tableur (UTF-8, point-virgule).
"""


def _json(valeur: Any) -> bytes:
    return json.dumps(valeur, ensure_ascii=False, indent=2, default=str).encode()


def _csv(entetes: tuple[str, ...], lignes: list[tuple[Any, ...]]) -> bytes:
    return en_csv(entetes, lignes).encode()


def _comptage(valeur: Any) -> Any:
    return "" if valeur is None else valeur


@dataclass(frozen=True)
class Matiere:
    """Tout ce que l'archive reprend, lu dans la base et déjà projeté."""

    reference: str
    nom: str
    emetteur: str
    jour: date
    detail: dict[str, Any]
    activites: list[dict[str, Any]]
    contenus: list[dict[str, Any]]
    plans: list[dict[str, Any]]
    actions: list[dict[str, Any]]
    risques: list[dict[str, Any]]
    indicateurs: dict[str, Any]
    bilan: dict[str, Any]
    argent: dict[str, Any]
    # (ligne du tableau des fichiers, chemin sur le disque, nom dans l'archive)
    fichiers: list[tuple[tuple[Any, ...], Path, str]]
    poids_fichiers: int


async def rassembler(
    session: AsyncSession, campagne: Campagne, parametres: ParametresCampagnes
) -> Matiere:
    """Lit dans la base tout ce que l'archive reprend."""
    activites = list(
        await session.scalars(
            select(Activite).where(Activite.campagne_id == campagne.id).order_by(Activite.jour)
        )
    )
    structure = (
        await session.get(Structure, campagne.structure_id) if campagne.structure_id else None
    )
    publies = (await diffusion.lire(session, [campagne])).jours
    contenus = await session.scalars(
        select(Contenu).where(Contenu.campagne_id == campagne.id).order_by(Contenu.id)
    )
    plans = await session.scalars(
        select(PlanDigital)
        .where(PlanDigital.campagne_id == campagne.id)
        .options(selectinload(PlanDigital.offres).selectinload(OffreDigitale.contenu))
        .order_by(PlanDigital.jour)
    )
    actions = list(
        await session.scalars(
            select(Action).where(Action.campagne_id == campagne.id).order_by(Action.position)
        )
    )
    titres = {a.id: a.titre for a in actions}
    risques = await session.scalars(
        select(Risque).where(Risque.campagne_id == campagne.id).order_by(Risque.id)
    )
    lignes_fichiers = list(
        await session.scalars(
            select(Fichier).where(Fichier.campagne_id == campagne.id).order_by(Fichier.id)
        )
    )
    dossier = fichiers.dossier(parametres)
    return Matiere(
        reference=campagne.reference,
        nom=campagne.nom,
        emetteur=parametres.nom_service,
        jour=horloge.aujourd_hui(),
        detail=vues.campagne_detail(campagne, activites, structure, parametres, complet=True),
        activites=[vues.activite(a) for a in activites],
        contenus=[vues.contenu(c, campagne, publies.get(c.id)) for c in contenus],
        plans=[
            vues.plan(p, [vues.offre(o, o.contenu, campagne, equipe=True) for o in p.offres])
            for p in plans
        ],
        actions=[vues.action(a, titres) for a in actions],
        risques=[vues.risque(r) for r in risques],
        indicateurs=await indicateurs.lire(session, campagne),
        bilan=await bilans.lire(session, campagne),
        argent=await moyens.tableau(session, campagne),
        fichiers=[
            (
                (
                    f.nom,
                    vues.fichier(f)["libelle_categorie"],
                    f.type_mime,
                    f.taille,
                    f.empreinte,
                    "oui" if f.pour_benevoles else "non",
                    "oui" if f.pour_partenaires else "non",
                ),
                fichiers.chemin(dossier, f),
                # Deux fichiers peuvent porter le même nom : l'identifiant les distingue.
                f"fichiers/{str(f.id)[-6:]}-{f.nom}",
            )
            for f in lignes_fichiers
        ],  # fmt: skip
        poids_fichiers=sum(f.taille for f in lignes_fichiers),
    )


def composer(m: Matiere, *, avec_fichiers: bool, poids_max: int) -> tuple[bytes, dict[str, Any]]:
    """L'archive et ce qu'elle contient (pour le journal). Du calcul et du disque : à appeler
    hors de la boucle asynchrone."""
    embarques = avec_fichiers and m.poids_fichiers <= poids_max
    semaines = sorted({int(n) for i in m.indicateurs["indicateurs"] for n in i["valeurs"]})
    tampon = BytesIO()
    with zipfile.ZipFile(tampon, "w", zipfile.ZIP_DEFLATED) as zip_:
        zip_.writestr("campagne.json", _json(m.detail))
        zip_.writestr(
            "activites.csv",
            _csv(
                (
                    "Titre", "Nature", "Jour", "Début", "Fin", "Lieu", "Responsable", "Prévu",
                    "Observé", "Preuve", "État", "Autorisation", "Matériel", "Repli",
                ),
                [
                    (
                        a["titre"], a["libelle_nature"], a["jour"], a["heure_debut"],
                        a["heure_fin"], a["lieu"], a["responsable"], a["prevu"],
                        _comptage(a["observe"]), a["preuve"], a["libelle_statut"],
                        a["libelle_autorisation"], a["materiel"], a["secours"],
                    )
                    for a in m.activites
                ],
            ),
        )  # fmt: skip
        zip_.writestr(
            "contenus.csv",
            _csv(
                (
                    "Titre", "Format", "Canal", "État", "Texte de publication", "Lien", "Version",
                    "Validée", "Validée le", "Référence", "Relecteur", "Prévu le", "Diffusé le",
                    "Pré-test",
                ),
                [
                    (
                        c["titre"], c["format"], c["canal"], c["libelle_statut"],
                        c["texte_publication"], c["lien"], c["version"],
                        "oui" if c["approuve"] else "non", c["approuve_le"], c["reference"],
                        c["relecteur"], c["prevu_le"], c["publie_le"], c["pretest"],
                    )
                    for c in m.contenus
                ],
            ),
        )  # fmt: skip
        zip_.writestr("plans-digitaux.json", _json(m.plans))
        zip_.writestr(
            "actions.csv",
            _csv(
                (
                    "Étape", "Action", "Responsable", "Échéance", "État", "Après", "Preuve",
                    "Blocage",
                ),
                [
                    (
                        a["libelle_phase"], a["titre"], a["responsable"], a["echeance"],
                        a["libelle_statut"], a["attend"], a["preuve"], a["blocage"],
                    )
                    for a in m.actions
                ],
            ),
        )  # fmt: skip
        zip_.writestr(
            "risques.csv",
            _csv(
                ("Risque", "Probabilité", "Gravité", "Parade", "Responsable", "Suivi"),
                [
                    (
                        r["titre"], r["libelle_probabilite"], r["libelle_gravite"], r["parade"],
                        r["responsable"], r["libelle_statut"],
                    )
                    for r in m.risques
                ],
            ),
        )  # fmt: skip
        zip_.writestr(
            "indicateurs.csv",
            _csv(
                (
                    "Code", "Indicateur", "Définition", "Source", "Niveau", "Valeurs", "Cible",
                    "Total", *("Avant" if n == 0 else f"S{n}" for n in semaines),
                ),
                [
                    (
                        i["code"], i["libelle"], i["definition"], i["source"], i["libelle_niveau"],
                        i["libelle_calcul"], i["cible"], i["total"]["affichage"],
                        *(i["valeurs"].get(str(n), {}).get("affichage", "") for n in semaines),
                    )
                    for i in m.indicateurs["indicateurs"]
                ],
            ),
        )  # fmt: skip
        zip_.writestr(
            "budget.csv",
            _csv(
                ("Poste", "Catégorie", "Prévu", "Engagé", "Payé", "Note"),
                [
                    (
                        ligne["poste"], ligne["libelle_categorie"], ligne["prevu"],
                        ligne["engage"], ligne["paye"], ligne["note"],
                    )
                    for ligne in m.argent["budget"]["lignes"]
                ],
            ),
        )  # fmt: skip
        zip_.writestr(
            "partenariats.csv",
            _csv(
                (
                    "Structure", "Nature", "Objet", "Demandé", "Promis", "Reçu", "Suivi",
                    "Prochaine action", "Échéance", "Contrepartie", "Contrepartie rendue",
                ),
                [
                    (
                        p["structure"], p["libelle_nature"], p["objet"], p["montant_demande"],
                        p["montant_promis"], p["montant_recu"], p["libelle_statut"],
                        p["prochaine_action"], p["echeance"], p["contrepartie"],
                        "oui" if p["contrepartie_rendue"] else "non",
                    )
                    for p in m.argent["partenariats"]["lignes"]
                ],
            ),
        )  # fmt: skip
        zip_.writestr("bilan.json", _json(m.bilan))
        zip_.writestr(
            "rapport.pdf",
            documents.rapport_pdf(
                documents.Rapport(
                    emetteur=m.emetteur,
                    campagne=m.detail,
                    bilan=m.bilan,
                    actions=m.actions,
                    risques=m.risques,
                    indicateurs=m.indicateurs,
                    editee_le=m.jour,
                    annexes=documents.annexes_moyens(m.argent),
                )
            ),
        )
        zip_.writestr(
            "fichiers.csv",
            _csv(
                (
                    "Nom", "Catégorie", "Type", "Octets", "Empreinte SHA-256", "Bénévoles",
                    "Partenaires",
                ),
                [ligne for ligne, _, _ in m.fichiers],
            ),
        )  # fmt: skip
        joints = 0
        if embarques:
            for _, source, nom in m.fichiers:
                if source.is_file():
                    zip_.write(source, nom)
                    joints += 1
        if not m.fichiers:
            dit = "(aucun fichier dans cette campagne)"
        elif embarques:
            dit = "les fichiers de la campagne"
        elif avec_fichiers:
            dit = "(trop lourds pour cette archive : téléchargez-les un à un depuis l'outil)"
        else:
            dit = "(non demandés : cochez « avec les fichiers » pour les joindre)"
        zip_.writestr(
            "LISEZ-MOI.txt",
            LISEZ_MOI.format(
                reference=m.reference,
                nom=m.nom,
                jour=documents.date_longue(m.jour),
                emetteur=m.emetteur,
                fichiers=dit,
            ),
        )
    contenu = tampon.getvalue()
    return contenu, {"fichiers": joints, "octets": len(contenu)}
