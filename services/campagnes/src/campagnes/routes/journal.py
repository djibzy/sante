"""Le journal d'audit, lu par le propriétaire : qui a fait quoi, sur quelle fiche, quand.

Chaque écriture sensible y laisse une ligne, dans la transaction de l'action (`acces.tracer`).
Une ligne dit qu'une fiche a été créée, modifiée, exportée ou effacée ; elle ne porte jamais le
contenu de la fiche. Le propriétaire seul le lit : c'est lui qui répond de l'outil. L'adresse IP
reste dans la base pour l'exploitant, un an au plus ; elle n'est pas montrée ici.

Le journal se lit, il ne se corrige pas : aucune route ne modifie ni n'efface une ligne.
"""

from datetime import UTC, date, datetime, time, timedelta
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from campagnes import acces, vues
from campagnes.acces import Contexte
from campagnes.models import JournalAudit, Membre
from campagnes.referentiel import FAMILLES_JOURNAL, Role
from campagnes.routes import Limite, invalide
from socle.db import session_db

routeur = APIRouter(prefix="/api/v1", tags=["journal"])
PROPRIETAIRE = acces.exiger(Role.PROPRIETAIRE)
# La famille d'une action est ce qui précède son point : « campagne », « profil », « fichier »…
Famille = Annotated[str, Query(pattern=r"^[a-z_]{1,40}$")]
Reference = Annotated[str, Query(max_length=20)]
SANS_ACCES = "Compte sans accès aujourd'hui"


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

    reponse: dict[str, Any] = {
        "entrees": [vues.entree_journal(e, qui(e)) for e in page],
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
