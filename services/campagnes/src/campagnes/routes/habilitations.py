"""Entrer dans Campagnes : mon contexte, la notice et ma demande d'espace, puis la décision du
propriétaire ou de la direction, les habilitations et le responsable de l'annuaire.

Une demande ne donne aucun droit avant une décision. Personne ne modifie son propre accès.
"""

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from campagnes import acces, horloge, referentiel, vues
from campagnes.acces import Contexte
from campagnes.models import Campagne, DemandeAcces, Membre, Profil, Reglage, Structure
from campagnes.notice import notice
from campagnes.referentiel import (
    COORDINATION,
    LIBELLES_ROLE,
    ROLES_LOCAUX,
    Role,
    StatutDemande,
    StatutMembre,
)
from campagnes.routes import (
    COORDINATEUR,
    conflit,
    gestion_des_acces,
    introuvable,
    invalide,
    parametres,
)
from campagnes.schemas import (
    AVERTISSEMENT,
    DecisionEntree,
    DemandeEntree,
    EditeurEntree,
    Habilitation,
    MembreModif,
)
from socle.db import session_db
from socle.limites import LimiteDebit

routeur = APIRouter(prefix="/api/v1", tags=["accès"])
# Par adresse IP. Large : à une réunion de lancement, tous les bénévoles partagent une connexion.
LIMITE_DEMANDES = Depends(LimiteDebit("demandes-acces", nombre=120, secondes=600))
TENTATIVES_MAX = 20
CHARGEMENT = (selectinload(Membre.campagnes), selectinload(Membre.structure))


@routeur.get("/moi", summary="Mon rôle, mon périmètre et l'état de ma demande")
async def moi(
    ctx: Contexte = Depends(acces.contexte), session: AsyncSession = Depends(session_db)
) -> dict[str, Any]:
    references: list[str] = []
    if ctx.campagnes:
        numeros = await session.scalars(
            select(Campagne.numero).where(Campagne.id.in_(ctx.campagnes)).order_by(Campagne.numero)
        )
        references = [f"CA-{n}" for n in numeros]
    editeur = await acces.editeur_annuaire(session)
    demande = None
    if ctx.role is None:
        demande = await session.scalar(
            select(DemandeAcces).where(DemandeAcces.compte_id == ctx.compte_id)
        )
    return {
        "nom": ctx.nom,
        "role": ctx.role,
        "libelle_role": LIBELLES_ROLE[ctx.role] if ctx.role else "",
        "toutes_campagnes": ctx.toutes_campagnes,
        "campagnes": references,
        "gere_les_acces": ctx.gere_les_acces,
        "editeur_annuaire": editeur is not None and editeur == ctx.compte_id,
        "annuaire_sans_editeur": editeur is None if ctx.role in COORDINATION else None,
        "demande": vues.demande(demande, propre=True) if demande else None,
        "avertissement": AVERTISSEMENT,
    }


@routeur.get("/referentiel", summary="Listes fermées : états, disponibilités, catalogue digital")
async def lire_referentiel(_: Contexte = Depends(acces.contexte)) -> dict[str, Any]:
    def liste(libelles: dict[Any, str]) -> list[dict[str, str]]:
        return [{"cle": str(k.value), "libelle": v} for k, v in libelles.items()]

    return {
        "modes": [m.value for m in referentiel.Mode],
        "cycles": liste(referentiel.LIBELLES_CYCLE),
        "statuts_activite": liste(referentiel.LIBELLES_ACTIVITE),
        "statuts_contenu": liste(referentiel.LIBELLES_CONTENU),
        "disponibilites": liste(referentiel.LIBELLES_DISPONIBILITE),
        "statuts_mission": liste(referentiel.LIBELLES_MISSION),
        "presences": liste(referentiel.LIBELLES_PRESENCE),
        "types_demande": liste(referentiel.LIBELLES_TYPE_DEMANDE),
        "roles": [{"cle": r.value, "libelle": LIBELLES_ROLE[r]} for r in ROLES_LOCAUX],
        "motifs_revue": liste(referentiel.LIBELLES_MOTIF),
        "formats": referentiel.FORMATS,
        "mesures": referentiel.MESURES,
        "reseaux": [
            {
                "cle": cle,
                "nom": referentiel.nom_reseau(cle),
                "formats": {
                    f: referentiel.mesures_admises(cle, f)
                    for f in referentiel.RESEAUX[cle]["formats"]  # type: ignore[attr-defined]
                },
            }
            for cle in referentiel.RESEAUX
        ],
        "petit_nombre": "moins de 5",
        "avertissement": AVERTISSEMENT,
    }


# --- Ma demande d'espace --------------------------------------------------------------------


async def _demande(
    session: AsyncSession, compte_id: UUID, verrou: bool = False
) -> DemandeAcces | None:
    requete = select(DemandeAcces).where(DemandeAcces.compte_id == compte_id)
    return await session.scalar(requete.with_for_update() if verrou else requete)


async def _blocage(session: AsyncSession, ctx: Contexte, demande: DemandeAcces | None) -> str:
    if ctx.role:
        return "Votre espace est déjà actif."
    if await session.scalar(select(Membre.id).where(Membre.compte_id == ctx.compte_id)):
        return (
            "Un accès est déjà enregistré pour ce compte. Contactez la direction pour vérifier "
            "sa réactivation ou son échéance."
        )
    if demande and demande.statut == StatutDemande.APPROUVEE:
        return "Cette demande a déjà été acceptée. Contactez la direction pour vérifier l'accès."
    if demande and demande.tentative >= TENTATIVES_MAX:
        return "Cette demande ne peut plus être renvoyée. Contactez la direction."
    return ""


@routeur.get("/demande", summary="La notice à lire, et ma demande si elle existe")
async def lire_ma_demande(
    request: Request,
    ctx: Contexte = Depends(acces.contexte),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    demande = await _demande(session, ctx.compte_id)
    motif = await _blocage(session, ctx, demande)
    return {
        "notice": notice(parametres(request)),
        "demande": vues.demande(demande, propre=True) if demande else None,
        "peut_demander": not motif,
        "motif": motif,
    }


@routeur.post(
    "/demande",
    summary="Demander mon espace, après lecture de la notice",
    dependencies=[LIMITE_DEMANDES],
)
async def envoyer_ma_demande(
    donnees: DemandeEntree,
    request: Request,
    ctx: Contexte = Depends(acces.contexte),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    demande = await _demande(session, ctx.compte_id, verrou=True)
    motif = await _blocage(session, ctx, demande)
    if motif:
        raise conflit(motif)
    lue = notice(parametres(request))
    if (donnees.notice_version, donnees.notice_empreinte) != (lue["version"], lue["empreinte"]):
        raise conflit("La notice a changé : relisez-la avant d'envoyer votre demande.")
    maintenant = horloge.maintenant()
    if demande is None:
        demande = DemandeAcces(compte_id=ctx.compte_id, nom=donnees.nom, type=donnees.type)
        session.add(demande)
    else:
        acces.verifier_revision(demande, donnees.revision_attendue)
        if demande.statut == StatutDemande.REFUSEE:
            demande.tentative += 1
            demande.statut = StatutDemande.EN_ATTENTE
            demande.decide_par = demande.decide_le = None
            demande.note_decision = ""
        demande.revision += 1
    demande.nom, demande.type, demande.localite = donnees.nom, donnees.type, donnees.localite
    demande.notice_version = lue["version"]
    demande.notice_empreinte = lue["empreinte"]
    demande.consenti_le = maintenant
    await session.flush()
    acces.tracer(
        session,
        ctx,
        request,
        "demande.envoyee",
        "demande",
        demande.id,
        {"type": demande.type, "tentative": demande.tentative, "notice": lue["version"]},
    )
    await session.commit()
    return vues.demande(demande, propre=True)


@routeur.post(
    "/demande/retrait",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Retirer ma demande : elle est effacée",
)
async def retirer_ma_demande(
    request: Request,
    ctx: Contexte = Depends(acces.contexte),
    session: AsyncSession = Depends(session_db),
) -> None:
    demande = await _demande(session, ctx.compte_id, verrou=True)
    if demande is None:
        raise introuvable("Aucune demande à retirer")
    if demande.statut == StatutDemande.APPROUVEE:
        raise conflit("Votre accès est actif : demandez son retrait à la direction.")
    acces.tracer(session, ctx, request, "demande.retiree", "demande", demande.id)
    await session.delete(demande)
    await session.commit()


# --- Décisions et habilitations ---------------------------------------------------------------


async def _membre(session: AsyncSession, membre_id: UUID, verrou: bool = False) -> Membre:
    requete = (
        select(Membre)
        .where(Membre.id == membre_id)
        .options(*CHARGEMENT)
        .execution_options(populate_existing=True)
    )
    membre = await session.scalar(requete.with_for_update(of=Membre) if verrou else requete)
    if membre is None:
        raise introuvable("Accès inconnu")
    return membre


async def _habiliter(
    session: AsyncSession,
    ctx: Contexte,
    membre: Membre | None,
    compte_id: UUID,
    nom: str,
    habilitation: Habilitation,
) -> Membre:
    """Vérifie l'habilitation demandée et l'applique à un accès nouveau ou existant."""
    if habilitation.role not in ROLES_LOCAUX:
        raise invalide("Le rôle de propriétaire se donne dans le service Comptes.")
    campagnes: list[Campagne] = []
    if habilitation.campagnes:
        numeros = {acces.numero(reference) for reference in habilitation.campagnes}
        campagnes = list(
            await session.scalars(select(Campagne).where(Campagne.numero.in_(numeros)))
        )
        if len(campagnes) != len(numeros):
            raise invalide("Une campagne du périmètre est inconnue.")
    nominatif = habilitation.role in (Role.BENEVOLE, Role.PARTENAIRE)
    if nominatif and (habilitation.toutes_campagnes or not campagnes):
        raise invalide("Un bénévole ou un partenaire reçoit des campagnes nommées, jamais toutes.")
    if not habilitation.toutes_campagnes and not campagnes:
        raise invalide("Choisissez au moins une campagne, ou toutes les campagnes.")
    if habilitation.expire_le and habilitation.expire_le <= horloge.maintenant():
        raise invalide("L'échéance doit être dans le futur.")
    structure_id = profil_id = None
    if habilitation.role == Role.PARTENAIRE:
        if habilitation.structure_id is None or habilitation.profil_id is not None:
            raise invalide("Un partenaire est rattaché à une structure, et à elle seule.")
        if await session.get(Structure, habilitation.structure_id) is None:
            raise invalide("Structure inconnue.")
        structure_id = habilitation.structure_id
    elif habilitation.role == Role.BENEVOLE:
        if habilitation.profil_id is None or habilitation.structure_id is not None:
            raise invalide("Un bénévole est rattaché à sa fiche de l'annuaire, et à elle seule.")
        profil = await session.get(Profil, habilitation.profil_id)
        if profil is None or profil.statut_demande != StatutDemande.APPROUVEE:
            raise invalide("La fiche du bénévole doit exister et être approuvée.")
        deja = await session.scalar(
            select(Membre.id).where(
                Membre.profil_id == profil.id,
                Membre.statut == StatutMembre.ACTIF,
                Membre.compte_id != compte_id,
            )
        )
        if deja:
            raise conflit("Cette fiche est déjà liée à un autre compte.")
        profil_id = profil.id
    elif habilitation.structure_id or habilitation.profil_id:
        raise invalide("Ce rôle ne se rattache ni à une structure ni à une fiche de bénévole.")

    if membre is None:
        membre = await session.scalar(
            select(Membre).where(Membre.compte_id == compte_id).options(*CHARGEMENT)
        )
    if membre is None:
        membre = Membre(compte_id=compte_id, cree_par=ctx.compte_id, campagnes=[])
        session.add(membre)
    membre.nom = nom or membre.nom
    membre.role = habilitation.role
    membre.toutes_campagnes = habilitation.toutes_campagnes
    membre.campagnes = [] if habilitation.toutes_campagnes else campagnes
    membre.structure_id, membre.profil_id = structure_id, profil_id
    membre.statut = StatutMembre.ACTIF
    membre.expire_le = habilitation.expire_le
    await session.flush()
    return membre


def _details(membre: Membre) -> dict[str, Any]:
    return {
        "role_donne": membre.role,
        "toutes_campagnes": membre.toutes_campagnes,
        "campagnes": sorted(c.reference for c in membre.campagnes),
    }


@routeur.get("/admin/demandes", summary="Demandes d'espace à examiner")
async def lister_les_demandes(
    statut: StatutDemande | None = None,
    _: Contexte = Depends(gestion_des_acces),
    session: AsyncSession = Depends(session_db),
) -> list[dict[str, Any]]:
    requete = select(DemandeAcces).order_by(DemandeAcces.modifie_le.desc()).limit(200)
    if statut:
        requete = requete.where(DemandeAcces.statut == statut)
    return [vues.demande(d) for d in await session.scalars(requete)]


@routeur.post("/admin/demandes/{demande_id}/decision", summary="Accepter ou refuser une demande")
async def decider(
    demande_id: UUID,
    donnees: DecisionEntree,
    request: Request,
    ctx: Contexte = Depends(gestion_des_acces),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    demande = await session.get(DemandeAcces, demande_id, with_for_update=True)
    if demande is None:
        raise introuvable("Demande inconnue")
    acces.verifier_revision(demande, donnees.revision_attendue)
    if demande.statut != StatutDemande.EN_ATTENTE:
        raise conflit("Cette demande a déjà reçu une décision.")
    if demande.compte_id == ctx.compte_id:
        raise acces.refuser("Personne ne décide de sa propre demande.")
    details: dict[str, Any] = {}
    if donnees.action == "approuver":
        if donnees.habilitation is None:
            raise invalide("Précisez le rôle et les campagnes accordés.")
        membre = await _habiliter(
            session, ctx, None, demande.compte_id, demande.nom, donnees.habilitation
        )
        demande.statut, demande.membre_id = StatutDemande.APPROUVEE, membre.id
        details = _details(membre)
    else:
        demande.statut = StatutDemande.REFUSEE
    demande.revision += 1
    demande.decide_par, demande.decide_le = ctx.compte_id, horloge.maintenant()
    demande.note_decision = donnees.note
    acces.tracer(session, ctx, request, f"demande.{demande.statut}", "demande", demande.id, details)
    await session.commit()
    return vues.demande(demande)


@routeur.get("/admin/membres", summary="Les accès donnés")
async def lister_les_membres(
    _: Contexte = Depends(gestion_des_acces), session: AsyncSession = Depends(session_db)
) -> list[dict[str, Any]]:
    membres = await session.scalars(select(Membre).options(*CHARGEMENT).order_by(Membre.nom))
    return [vues.membre(m) for m in membres]


@routeur.patch("/admin/membres/{membre_id}", summary="Changer un rôle ou un périmètre")
async def modifier_un_membre(
    membre_id: UUID,
    donnees: MembreModif,
    request: Request,
    ctx: Contexte = Depends(gestion_des_acces),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    membre = await _membre(session, membre_id, verrou=True)
    if membre.compte_id == ctx.compte_id:
        raise acces.refuser("Personne ne modifie son propre accès.")
    if donnees.role not in COORDINATION and membre.compte_id == await acces.editeur_annuaire(
        session
    ):
        raise conflit("Ce membre tient l'annuaire : nommez d'abord un autre responsable.")
    await _habiliter(session, ctx, membre, membre.compte_id, membre.nom, donnees)
    acces.tracer(session, ctx, request, "membre.modifie", "membre", membre.id, _details(membre))
    await session.commit()
    return vues.membre(await _membre(session, membre_id))


@routeur.post("/admin/membres/{membre_id}/retrait", summary="Retirer un accès")
async def retirer_un_membre(
    membre_id: UUID,
    request: Request,
    ctx: Contexte = Depends(gestion_des_acces),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    membre = await _membre(session, membre_id, verrou=True)
    if membre.compte_id == ctx.compte_id:
        raise acces.refuser("Personne ne retire son propre accès.")
    if membre.compte_id == await acces.editeur_annuaire(session):
        raise conflit("Ce membre tient l'annuaire : nommez d'abord un autre responsable.")
    membre.statut = StatutMembre.RETIRE
    acces.tracer(session, ctx, request, "membre.retire", "membre", membre.id)
    await session.commit()
    return vues.membre(await _membre(session, membre_id))


# --- Le responsable de l'annuaire ---------------------------------------------------------------


@routeur.get("/admin/editeur-annuaire", summary="Qui tient l'annuaire des bénévoles")
async def lire_l_editeur(
    ctx: Contexte = Depends(COORDINATEUR), session: AsyncSession = Depends(session_db)
) -> dict[str, Any]:
    reglage = await session.get(Reglage, acces.EDITEUR)
    valeur = reglage.valeur if reglage else {}
    return {
        "defini": bool(valeur.get("compte_id")),
        "nom": valeur.get("nom", ""),
        "moi": valeur.get("compte_id") == str(ctx.compte_id),
    }


@routeur.put("/admin/editeur-annuaire", summary="Nommer le seul compte qui modifie l'annuaire")
async def nommer_l_editeur(
    donnees: EditeurEntree,
    request: Request,
    ctx: Contexte = Depends(acces.exiger(Role.PROPRIETAIRE)),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    if donnees.membre_id is None:
        compte_id, nom = ctx.compte_id, ctx.nom
    else:
        membre = await _membre(session, donnees.membre_id)
        expire = membre.expire_le and membre.expire_le <= horloge.maintenant()
        if membre.statut != StatutMembre.ACTIF or expire or membre.role not in COORDINATION:
            raise invalide("Le responsable de l'annuaire a un accès actif de coordination.")
        compte_id, nom = membre.compte_id, membre.nom
    reglage = await session.get(Reglage, acces.EDITEUR, with_for_update=True)
    ancien = reglage.valeur.get("compte_id", "") if reglage else ""
    valeur = {"compte_id": str(compte_id), "nom": nom}
    if reglage is None:
        session.add(Reglage(cle=acces.EDITEUR, valeur=valeur))
    else:
        reglage.valeur = valeur
    acces.tracer(
        session,
        ctx,
        request,
        "annuaire.editeur",
        "reglage",
        acces.EDITEUR,
        {"avant": ancien, "apres": str(compte_id)},
    )
    await session.commit()
    return {"defini": True, "nom": nom, "moi": compte_id == ctx.compte_id}
