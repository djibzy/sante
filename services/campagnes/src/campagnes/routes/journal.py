"""Le journal d'audit, lu par le propriétaire : qui a fait quoi, sur quelle fiche, quand.

Chaque écriture sensible y laisse une ligne, dans la transaction de l'action (`acces.tracer`).
Une ligne dit qu'une fiche a été créée, modifiée, exportée ou effacée ; elle ne porte jamais le
contenu de la fiche. Le propriétaire seul le lit : c'est lui qui répond de l'outil. L'adresse IP
reste dans la base pour l'exploitant, un an au plus ; elle n'est pas montrée ici.

Le journal se lit, il ne se corrige pas : aucune route ne modifie ni n'efface une ligne.
"""

from collections import defaultdict
from datetime import UTC, date, datetime, time, timedelta
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from campagnes import acces, vues
from campagnes.acces import Contexte
from campagnes.models import (
    Action,
    Activite,
    Affectation,
    Campagne,
    Contenu,
    DemandeAcces,
    Fichier,
    Indicateur,
    JournalAudit,
    LigneBudget,
    Membre,
    OffreDigitale,
    Partenariat,
    Profil,
    Risque,
    Structure,
)
from campagnes.referentiel import FAMILLES_JOURNAL, Role
from campagnes.routes import Limite, invalide
from socle.db import session_db

routeur = APIRouter(prefix="/api/v1", tags=["journal"])
PROPRIETAIRE = acces.exiger(Role.PROPRIETAIRE)
# La famille d'une action est ce qui précède son point : « campagne », « profil », « fichier »…
Famille = Annotated[str, Query(pattern=r"^[a-z_]{1,40}$")]
Reference = Annotated[str, Query(max_length=20)]
SANS_ACCES = "Compte sans accès aujourd'hui"


# Le nom sous lequel l'équipe connaît chaque sorte de fiche.
NOMS: dict[str, tuple[Any, Any]] = {
    "action": (Action.id, Action.titre),
    "activite": (Activite.id, Activite.titre),
    "affectation": (Affectation.id, Affectation.titre),
    "budget": (LigneBudget.id, LigneBudget.poste),
    "contenu": (Contenu.id, Contenu.titre),
    "demande": (DemandeAcces.id, DemandeAcces.nom),
    "fichier": (Fichier.id, Fichier.nom),
    "indicateur": (Indicateur.id, Indicateur.libelle),
    "membre": (Membre.id, Membre.nom),
    "partenariat": (Partenariat.id, Partenariat.objet),
    # Une publication se reconnaît au texte qu'elle porte.
    "plan": (OffreDigitale.plan_id, Contenu.titre),
    "profil": (Profil.id, func.concat(Profil.prenom, " ", Profil.nom)),
    "risque": (Risque.id, Risque.titre),
    "structure": (Structure.id, Structure.nom),
}


def _uuid(valeur: Any) -> UUID | None:
    try:
        return UUID(valeur) if isinstance(valeur, str) else None
    except ValueError:
        return None


async def _noms(session: AsyncSession, page: list[JournalAudit]) -> dict[str, str]:
    """Le nom actuel des fiches que ces lignes citent. Une fiche effacée n'a plus de nom : sa
    ligne garde son identifiant."""
    voulus: dict[str, set[UUID]] = defaultdict(set)
    references: set[str] = set()
    for e in page:
        cites = [(e.objet_type or "", e.objet_id), *(e.details or {}).items()]
        for sorte, valeur in cites:
            ident = _uuid(valeur)
            if ident is not None and sorte in NOMS:
                voulus[sorte].add(ident)
            elif sorte == "campagne" and isinstance(valeur, str) and valeur.startswith("CA-"):
                references.add(valeur)
    noms: dict[str, str] = {}
    for sorte, idents in voulus.items():
        cle, nom = NOMS[sorte]
        requete = select(cle, nom).where(cle.in_(idents))
        if sorte == "plan":
            requete = requete.join(Contenu, Contenu.id == OffreDigitale.contenu_id)
        noms |= {str(ident): str(valeur) for ident, valeur in await session.execute(requete)}
    numeros = [int(r[3:]) for r in references if r[3:].isdigit()]
    if numeros:
        noms |= {
            f"CA-{numero}": nom
            for numero, nom in await session.execute(
                select(Campagne.numero, Campagne.nom).where(Campagne.numero.in_(numeros))
            )
        }
    return noms


def _debut(jour: date) -> datetime:
    return datetime.combine(jour, time.min, tzinfo=UTC)


@routeur.get("/journal", summary="Le journal d'audit, du plus récent au plus ancien")
async def lire_le_journal(
    famille: Famille | None = None,
    campagne: Reference | None = None,
    du: date | None = None,
    au: date | None = None,
    apres: UUID | None = None,
    limite: Limite = 50,
    ctx: Contexte = Depends(PROPRIETAIRE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    if du and au and au < du:
        raise invalide("La fin de la période précède son début.")
    # Les identifiants sont des UUID v7 : leur ordre est celui du temps.
    requete = select(JournalAudit).order_by(JournalAudit.id.desc()).limit(limite + 1)
    if famille:
        requete = requete.where(JournalAudit.action.like(f"{famille}.%"))
    if campagne:
        # Une campagne supprimée garde ses lignes : on cherche sa référence, pas sa fiche.
        reference = f"CA-{acces.numero(campagne)}"
        requete = requete.where(
            or_(
                JournalAudit.details["campagne"].astext == reference,
                and_(JournalAudit.objet_type == "campagne", JournalAudit.objet_id == reference),
            )
        )
    if du:
        requete = requete.where(JournalAudit.cree_le >= _debut(du))
    if au:
        requete = requete.where(JournalAudit.cree_le < _debut(au + timedelta(days=1)))
    if apres:
        requete = requete.where(JournalAudit.id < apres)
    lignes = list(await session.scalars(requete))
    page = lignes[:limite]

    comptes = {e.acteur_id for e in page if e.acteur_id}
    noms: dict[UUID, str] = {ctx.compte_id: ctx.nom}
    if comptes:
        membres = await session.execute(
            select(Membre.compte_id, Membre.nom).where(Membre.compte_id.in_(comptes))
        )
        noms |= {compte: nom for compte, nom in membres if nom}

    def qui(e: JournalAudit) -> str:
        if e.acteur_id is None:
            return "Outil (tâche automatique)"
        return noms.get(e.acteur_id, SANS_ACCES)

    cites = await _noms(session, page)
    reponse: dict[str, Any] = {
        "entrees": [vues.entree_journal(e, qui(e), cites) for e in page],
        "suivant": page[-1].id if len(lignes) > limite else None,
    }
    if apres is None:
        # Pour le filtre de l'écran : les familles d'actions présentes dans le journal.
        familles = await session.scalars(
            select(func.split_part(JournalAudit.action, ".", 1)).distinct()
        )
        reponse["familles"] = [
            {"cle": f, "libelle": FAMILLES_JOURNAL.get(f, f)} for f in sorted(familles) if f
        ]
    return reponse
