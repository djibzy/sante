"""Un projet du studio, de l'offre au bilan du mois.

L'équipe écrit l'offre et l'envoie par un lien secret ; la structure l'accepte avec son nom, et la
date est gardée. Une offre acceptée ne se modifie plus. Vient ensuite le calendrier : rien ne se
publie sans l'accord de la structure sur le texte exact, et un texte retouché redemande cet accord.
"""

from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import Select, delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from prestations import acces, calendrier, cles, messages, notifications
from prestations.config import ParametresPrestations
from prestations.etats import (
    LIBELLES_PROJET,
    LIBELLES_PUBLICATION,
    StatutDemande,
    StatutProjet,
    StatutPublication,
)
from prestations.linge import SERVICES, Service
from prestations.models import (
    BilanStudio,
    Demande,
    JournalAudit,
    ProjetStudio,
    PublicationStudio,
)
from prestations.schemas import (
    BilanVue,
    DecisionPublication,
    EnvoiAccords,
    LienSecret,
    ModificationProjet,
    NouveauProjet,
    ProjetResume,
    ProjetVue,
    PublicationVue,
    ReponseOffre,
    SaisieBilan,
    SaisiePublication,
)
from prestations.studio import AUCUN_PATIENT, CANAUX, FORMES, STUDIO, Canal, Forme, est_du_studio
from socle.audit import journaliser

_409 = status.HTTP_409_CONFLICT
_404 = status.HTTP_404_NOT_FOUND


def requete() -> Select[ProjetStudio]:
    return select(ProjetStudio).options(
        selectinload(ProjetStudio.publications), selectinload(ProjetStudio.bilans)
    )


async def projet(session: AsyncSession, reference: str, *, verrou: bool = False) -> ProjetStudio:
    demande = requete().where(ProjetStudio.numero == acces.numero(reference, "ST"))
    if verrou:
        demande = demande.with_for_update(of=ProjetStudio)
    trouve = await session.scalar(demande.execution_options(populate_existing=True))
    if trouve is None:
        raise HTTPException(_404, "Projet introuvable")
    return trouve


async def pour_la_structure(
    session: AsyncSession, reference: str, cle: str | None, *, verrou: bool = False
) -> ProjetStudio:
    trouve = await projet(session, reference, verrou=verrou)
    if not cles.reconnue(cle, trouve.empreinte_cle):
        # Même réponse qu'une référence inconnue : on ne révèle pas quels projets existent.
        raise HTTPException(_404, "Projet introuvable")
    return trouve


def _compter(publications: Sequence[PublicationStudio], statut: StatutPublication) -> int:
    return sum(1 for p in publications if p.statut == statut)


def resume(p: ProjetStudio) -> ProjetResume:
    return ProjetResume(
        reference=p.reference,
        structure=p.structure,
        libelle_service=SERVICES[Service(p.service)],
        statut=StatutProjet(p.statut),
        libelle_statut=LIBELLES_PROJET[StatutProjet(p.statut)],
        montant=p.montant,
        forme=Forme(p.forme),
        libelle_forme=FORMES[Forme(p.forme)],
        a_valider=_compter(p.publications, StatutPublication.PROPOSEE),
        a_revoir=_compter(p.publications, StatutPublication.A_REVOIR),
    )


def publication_vue(p: PublicationStudio) -> PublicationVue:
    return PublicationVue(
        id=p.id,
        prevue_le=p.prevue_le,
        libelle_jour=calendrier.date_longue(p.prevue_le),
        canal=Canal(p.canal),
        libelle_canal=CANAUX[Canal(p.canal)],
        texte=p.texte,
        lien_visuel=p.lien_visuel,
        statut=StatutPublication(p.statut),
        libelle_statut=LIBELLES_PUBLICATION[StatutPublication(p.statut)],
        remarque=p.remarque,
        decidee_le=p.decidee_le,
        decidee_par=p.decidee_par,
        publiee_le=p.publiee_le,
        version=p.modifie_le,
    )


def vue(p: ProjetStudio) -> ProjetVue:
    """Le projet vu par la structure (l'équipe y ajoute le téléphone et la demande)."""
    return ProjetVue(
        **resume(p).model_dump(),
        contact=p.contact,
        offre=p.offre,
        envoyee_le=p.envoyee_le,
        reponse_le=p.reponse_le,
        reponse_par=p.reponse_par,
        remarque=p.remarque,
        aucun_patient=AUCUN_PATIENT,
        publications=[publication_vue(x) for x in p.publications],
        bilans=[
            BilanVue(
                mois=b.mois,
                libelle_mois=calendrier.mois_en_toutes_lettres(b.mois),
                publications=sum(
                    1
                    for x in p.publications
                    if x.publiee_le is not None and f"{x.publiee_le:%Y-%m}" == b.mois
                ),
                abonnes=b.abonnes,
                messages_recus=b.messages_recus,
                commentaire=b.commentaire,
            )
            for b in p.bilans
        ],
    )


def tracer(
    session: AsyncSession,
    action: str,
    p: ProjetStudio,
    acteur_id: UUID | None,
    adresse_ip: str | None,
    **details: object,
) -> None:
    journaliser(
        session,
        JournalAudit,
        action=f"studio.{action}",
        acteur_id=acteur_id,
        objet_type="projet",
        objet_id=p.reference,
        details={"statut": p.statut, **details},
        adresse_ip=adresse_ip,
    )


async def creer(session: AsyncSession, donnees: NouveauProjet) -> ProjetStudio:
    demande = await acces.demande(session, donnees.demande_reference, verrou=True)
    service = Service(demande.service)
    if not est_du_studio(service):
        raise HTTPException(_409, "Cette demande n'est pas pour le studio")
    if await session.scalar(select(ProjetStudio.id).where(ProjetStudio.demande_id == demande.id)):
        raise HTTPException(_409, "Cette demande a déjà son projet")
    nouveau = ProjetStudio(
        demande_id=demande.id,
        service=demande.service,
        statut=StatutProjet.BROUILLON,
        structure=demande.structure,
        contact=demande.contact,
        telephone=demande.telephone,
        forme=STUDIO[service].forme,
        offre=donnees.offre.strip(),
        montant=donnees.montant,
    )
    session.add(nouveau)
    if demande.statut in (StatutDemande.NOUVELLE, StatutDemande.SANS_SUITE):
        demande.statut = StatutDemande.EN_DISCUSSION
    await session.flush()
    return nouveau


def modifier(p: ProjetStudio, donnees: ModificationProjet) -> list[str]:
    changements = donnees.model_dump(exclude_unset=True, exclude_none=True)
    if changements.get("telephone"):
        changements["telephone"] = acces.telephone(changements["telephone"])
    if changements.keys() & {"offre", "montant"}:
        if p.statut in (StatutProjet.ACCEPTEE, StatutProjet.TERMINE):
            raise HTTPException(_409, "Offre acceptée : elle ne se modifie plus")
        # La structure n'accepte jamais un texte changé sous ses yeux : l'offre se renvoie.
        p.statut = StatutProjet.BROUILLON
    for champ, valeur in changements.items():
        setattr(p, champ, valeur)
    return sorted(changements)


def envoyer(
    session: AsyncSession, parametres: ParametresPrestations, p: ProjetStudio
) -> LienSecret:
    """Un nouveau lien (le précédent cesse de marcher). Avant l'accord, c'est l'offre qui part."""
    cle = cles.nouvelle()
    p.empreinte_cle = cles.empreinte(cle)
    lien = f"{parametres.url_publique.rstrip('/')}/projet/{p.reference}?cle={cle}"
    if p.statut in (StatutProjet.BROUILLON, StatutProjet.ENVOYEE, StatutProjet.REFUSEE):
        p.statut = StatutProjet.ENVOYEE
        p.envoyee_le = calendrier.maintenant()
        texte = messages.offre_studio(parametres.nom_service, p.reference, lien)
    else:
        texte = messages.projet_studio(parametres.nom_service, p.reference, lien)
    if parametres.sms_branches:
        notifications.deposer(session, "projet", p.id, p.telephone, texte)
    return LienSecret(
        lien=lien,
        whatsapp=messages.whatsapp(p.telephone, texte),
        sms_envoye=parametres.sms_branches,
    )


def _prevenir_l_equipe(
    session: AsyncSession, parametres: ParametresPrestations, p: ProjetStudio, quoi: str
) -> None:
    for numero in parametres.telephones_equipe:
        notifications.deposer(
            session, "projet", p.id, numero, messages.reponse_studio(p.structure, p.reference, quoi)
        )


async def repondre(
    session: AsyncSession, parametres: ParametresPrestations, p: ProjetStudio, r: ReponseOffre
) -> None:
    if p.statut == StatutProjet.BROUILLON:
        raise HTTPException(_409, "Nous retouchons cette offre : vous recevrez un nouveau lien")
    if p.statut != StatutProjet.ENVOYEE:
        raise HTTPException(_409, "Vous avez déjà répondu à cette offre")
    p.statut = StatutProjet.ACCEPTEE if r.accepte else StatutProjet.REFUSEE
    p.reponse_le = calendrier.maintenant()
    p.reponse_par = r.nom.strip()
    p.remarque = r.remarque.strip()
    if r.accepte and p.demande_id is not None:
        demande = await session.get(Demande, p.demande_id, with_for_update=True)
        if demande is not None:
            demande.statut = StatutDemande.SIGNEE
    _prevenir_l_equipe(
        session, parametres, p, "offre " + LIBELLES_PROJET[StatutProjet(p.statut)].lower()
    )


def terminer(p: ProjetStudio) -> None:
    if p.statut != StatutProjet.ACCEPTEE:
        raise HTTPException(_409, "Seul un projet accepté se termine")
    p.statut = StatutProjet.TERMINE


def en_travail(p: ProjetStudio) -> None:
    if p.statut != StatutProjet.ACCEPTEE:
        raise HTTPException(_409, "Le calendrier s'ouvre une fois l'offre acceptée")


def publication(p: ProjetStudio, identifiant: UUID) -> PublicationStudio:
    trouvee = next((x for x in p.publications if x.id == identifiant), None)
    if trouvee is None:
        raise HTTPException(_404, "Publication introuvable")
    return trouvee


def ajouter(session: AsyncSession, p: ProjetStudio, d: SaisiePublication) -> None:
    en_travail(p)
    session.add(
        PublicationStudio(
            projet_id=p.id,
            prevue_le=d.prevue_le,
            canal=d.canal,
            texte=d.texte.strip(),
            lien_visuel=d.lien_visuel,
            statut=StatutPublication.PROPOSEE,
        )
    )


def retoucher(p: ProjetStudio, x: PublicationStudio, d: SaisiePublication) -> None:
    en_travail(p)
    if x.statut == StatutPublication.PUBLIEE:
        raise HTTPException(_409, "Déjà publiée")
    x.prevue_le, x.canal = d.prevue_le, d.canal
    x.texte, x.lien_visuel = d.texte.strip(), d.lien_visuel
    x.statut = StatutPublication.PROPOSEE
    x.decidee_le, x.decidee_par, x.remarque = None, "", ""


async def retirer(session: AsyncSession, p: ProjetStudio, x: PublicationStudio) -> None:
    en_travail(p)
    if x.statut == StatutPublication.PUBLIEE:
        raise HTTPException(_409, "Déjà publiée : elle compte dans le bilan")
    await session.execute(delete(PublicationStudio).where(PublicationStudio.id == x.id))


def publier(p: ProjetStudio, x: PublicationStudio) -> None:
    en_travail(p)
    if x.statut != StatutPublication.VALIDEE:
        raise HTTPException(_409, "La structure doit d'abord donner son accord sur ce texte")
    x.statut = StatutPublication.PUBLIEE
    x.publiee_le = calendrier.aujourd_hui()


def decider(
    session: AsyncSession,
    parametres: ParametresPrestations,
    p: ProjetStudio,
    x: PublicationStudio,
    d: DecisionPublication,
) -> None:
    en_travail(p)
    if x.statut == StatutPublication.PUBLIEE:
        raise HTTPException(_409, "Déjà publiée")
    if not _meme_version(x.modifie_le, d.version):
        raise HTTPException(_409, "Ce texte vient de changer : relisez-le")
    x.statut = StatutPublication.VALIDEE if d.valide else StatutPublication.A_REVOIR
    x.decidee_le = calendrier.maintenant()
    x.decidee_par = d.nom.strip()
    x.remarque = "" if d.valide else d.remarque.strip()
    if not d.valide:
        _prevenir_l_equipe(session, parametres, p, "une publication est à revoir")


def _meme_version(gardee: datetime, lue: datetime) -> bool:
    return abs((gardee - lue).total_seconds()) < 0.001


def demander_les_accords(
    session: AsyncSession, parametres: ParametresPrestations, p: ProjetStudio
) -> EnvoiAccords:
    en_travail(p)
    nombre = _compter(p.publications, StatutPublication.PROPOSEE)
    if not nombre:
        raise HTTPException(_409, "Aucune publication n'attend d'accord")
    texte = messages.publications_a_valider(parametres.nom_service, p.reference, nombre)
    if parametres.sms_branches:
        notifications.deposer(session, "projet", p.id, p.telephone, texte)
    return EnvoiAccords(
        nombre=nombre,
        whatsapp=messages.whatsapp(p.telephone, texte),
        sms_envoye=parametres.sms_branches,
    )


async def noter_bilan(session: AsyncSession, p: ProjetStudio, mois: str, d: SaisieBilan) -> None:
    if p.statut not in (StatutProjet.ACCEPTEE, StatutProjet.TERMINE):
        raise HTTPException(_409, "Le bilan se fait une fois l'offre acceptée")
    valeurs = {**d.model_dump(), "modifie_le": calendrier.maintenant()}
    await session.execute(
        insert(BilanStudio)
        .values(projet_id=p.id, mois=mois, **valeurs)
        .on_conflict_do_update(index_elements=["projet_id", "mois"], set_=valeurs)
    )
