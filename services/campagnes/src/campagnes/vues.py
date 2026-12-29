"""Ce que l'API rend : des projections écrites champ par champ. Un rôle ne reçoit que ce que sa
vue nomme — le bénévole sa fiche et ses missions, le partenaire ce qui lui est partagé."""

from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from uuid import UUID

from campagnes import acces, horloge, liens, mots_dieses, niveaux
from campagnes.comptages import composer
from campagnes.config import ParametresCampagnes
from campagnes.models import (
    Action,
    Activite,
    Affectation,
    Affiche,
    Campagne,
    Contenu,
    DemandeAcces,
    Evenement,
    Fichier,
    JournalAudit,
    LigneBudget,
    LogoAttestation,
    Membre,
    ObjectifDigital,
    OffreDigitale,
    Partenariat,
    PlanDigital,
    Profil,
    Proposition,
    RapportPublic,
    ReleveDigital,
    Risque,
    Signalement,
    Structure,
)
from campagnes.referentiel import (
    ACTIONS_OUVERTES,
    CLASSEMENT_MISSIONS,
    FERMEES,
    FORMATS,
    LIBELLES_ACTION,
    LIBELLES_ACTIVITE,
    LIBELLES_AFFICHE,
    LIBELLES_AUTORISATION,
    LIBELLES_CONTENU,
    LIBELLES_CYCLE,
    LIBELLES_DEMANDE,
    LIBELLES_DISPONIBILITE,
    LIBELLES_ESPACE_EVENEMENT,
    LIBELLES_EVENEMENT,
    LIBELLES_FAMILLE,
    LIBELLES_FICHIER,
    LIBELLES_GENRE_EVENEMENT,
    LIBELLES_GRAVITE,
    LIBELLES_JOURNAL,
    LIBELLES_MISSION,
    LIBELLES_MOTIF,
    LIBELLES_NATURE,
    LIBELLES_OUVERTURE,
    LIBELLES_PARTENARIAT,
    LIBELLES_PHASE,
    LIBELLES_PLAN,
    LIBELLES_POSTE,
    LIBELLES_PRESENCE,
    LIBELLES_PROPOSITION,
    LIBELLES_RELEVE,
    LIBELLES_RISQUE,
    LIBELLES_ROLE,
    LIBELLES_SIGNALEMENT,
    LIBELLES_SUIVI,
    LIBELLES_SUIVI_PARTENARIAT,
    LIBELLES_TYPE_DEMANDE,
    MESURES,
    PARTENARIATS_OUVERTS,
    SANS_LIEN,
    Autorisation,
    CategorieFichier,
    Cycle,
    Disponibilite,
    EspaceEvenement,
    GenreAffiche,
    GenreEvenement,
    Gravite,
    Mode,
    ModeChoix,
    MotifRevue,
    NatureActivite,
    NaturePartenariat,
    NatureSignalement,
    OuvertureAttestation,
    Phase,
    PosteBudget,
    Presence,
    Role,
    RoleLogo,
    StatutAction,
    StatutActivite,
    StatutContenu,
    StatutDemande,
    StatutEvenement,
    StatutMission,
    StatutPartenariat,
    StatutPlan,
    StatutProposition,
    StatutReleve,
    StatutRisque,
    StatutSignalement,
    TypeDemande,
    TypeMission,
    cibles_admises,
    mesures_admises,
    nom_reseau,
)

CIBLES = cibles_admises()


def structure(s: Structure) -> dict[str, Any]:
    return {
        "id": s.id,
        "nom": s.nom,
        "type": s.type,
        "region": s.region,
        "commune": s.commune,
        "contact_nom": s.contact_nom,
        "contact_canal": s.contact_canal,
        "validation_proprietaire": s.validation_proprietaire,
        "revision": s.revision,
    }


def identite(c: Campagne) -> dict[str, Any]:
    """Ce qui fait reconnaître la campagne à l'écran. Le logo se lit par
    /api/v1/campagnes/{reference}/logo, qui vérifie le rôle."""
    return {
        "slogan": c.slogan,
        "couleur": c.couleur,
        "logo": c.logo_id is not None,
        "mot_diese": c.mot_diese or mots_dieses.du_nom(c.nom),
    }


def logo_attestation(logo: LogoAttestation, fichier: Fichier | None) -> dict[str, Any]:
    return {
        "fichier_id": logo.fichier_id,
        "fichier": fichier.nom if fichier else "",
        "role": logo.role,
        "nom": logo.nom,
        "accord": logo.accord,
        "imprime": fichier is not None and (logo.role != RoleLogo.PARTENAIRE or bool(logo.accord)),
    }


def campagne_resume(c: Campagne) -> dict[str, Any]:
    return {
        "reference": c.reference,
        "nom": c.nom,
        "theme": c.theme,
        "identite": identite(c),
        "mode": c.mode,
        "cycle": c.cycle,
        "libelle_cycle": LIBELLES_CYCLE[Cycle(c.cycle)],
        "debut_le": c.debut_le,
        "fin_le": c.fin_le,
        "region": c.region,
        "commune": c.commune,
        "ouverte": c.cycle not in FERMEES,
        # Missions, relevés et accès effacés à la fin de la conservation ; le bilan est figé.
        "nominatif_efface_le": c.nominatif_efface_le,
        "revision": c.revision,
    }


def prerequis(c: Campagne, activites: Sequence[Activite]) -> dict[str, Any]:
    """Ce qui doit être réuni avant de passer à « Prêt » ou « En cours »."""
    controles = [
        ("cadrage", "Objectif et public précisés", bool(c.objectif.strip() and c.public.strip())),
        (
            "dates",
            "Dates de début et de fin renseignées",
            bool(c.debut_le and c.fin_le and c.fin_le >= c.debut_le),
        ),
        ("direction", "Lancement approuvé par la direction", c.validation_direction),
        ("reference", "Référence des décisions de validation", bool(c.reference_validations)),
    ]
    if c.mode != Mode.DIGITALE:
        # Créer une affiche ou une vidéo se fait de chez soi : pas de lieu à renseigner.
        sur_place = [a for a in activites if a.nature != NatureActivite.CREATION]
        controles.append(
            (
                "lieux",
                "Lieux de terrain renseignés, au moins une activité avec son lieu",
                bool(c.lieux.strip() and sur_place and all(a.lieu.strip() for a in sur_place)),
            )
        )
    if c.mode != Mode.PHYSIQUE:
        controles.append(("canaux", "Canaux de diffusion définis", bool(c.canaux)))
    if c.relecture_clinique_requise:
        controles.append(
            (
                "relecture",
                "Fond relu par un professionnel désigné",
                bool(c.validation_medicale and c.relecteur_clinique.strip()),
            )
        )
    if c.structure_id:
        controles.append(
            ("structure", "Périmètre approuvé par la structure", c.validation_structure)
        )
    return {
        "controles": [{"cle": k, "libelle": libelle, "ok": ok} for k, libelle, ok in controles],
        "pret": all(ok for _, _, ok in controles),
        "manquants": [libelle for _, libelle, ok in controles if not ok],
    }


def campagne_detail(
    c: Campagne,
    activites: Sequence[Activite],
    structure_: Structure | None,
    parametres: ParametresCampagnes,
    *,
    complet: bool,
) -> dict[str, Any]:
    """`complet` : pilotage (validations, portail partenaire). Sinon, le cadrage seul."""
    vue = {
        **campagne_resume(c),
        "structure": {"id": structure_.id, "nom": structure_.nom} if structure_ else None,
        "lieux": c.lieux,
        "public": c.public,
        "taille_audience": c.taille_audience,
        "langues": c.langues,
        "objectif": c.objectif,
        "changement": c.changement,
        "canaux": c.canaux,
        # L'analyse de départ et l'évaluation finale (étapes 1 et 5 d'une campagne).
        "constat": c.constat,
        "sources_constat": c.sources_constat,
        "lecons": c.lecons,
        "suites": c.suites,
        "evaluee_le": c.evaluee_le,
        "evaluable": c.cycle in (Cycle.EN_COURS, Cycle.EN_PAUSE, Cycle.CLOTUREE),
        "relecture_clinique_requise": c.relecture_clinique_requise,
        # La date appliquée, et celle que la direction a fixée (rien : fin + durée par défaut).
        "conservation_jusqu_au": acces.fin_de_conservation(c, parametres),
        "conservation_fixee": c.conservation_jusqu_au,
    }
    if complet:
        vue |= {
            "validation_medicale": c.validation_medicale,
            "validation_direction": c.validation_direction,
            "validation_structure": c.validation_structure,
            "relecteur_clinique": c.relecteur_clinique,
            "reference_validations": c.reference_validations,
            "portail_partenaire": c.portail_partenaire,
            "objectif_partenaire": c.objectif_partenaire,
            "recrutement_ouvert": c.recrutement_ouvert,
            "logo_id": c.logo_id,
            "signataire_nom": c.signataire_nom,
            "signataire_fonction": c.signataire_fonction,
            "attestation": {
                "jours_requis": c.attestation_jours_requis,
                "ouverture": c.attestation_ouverture,
                "libelle_ouverture": LIBELLES_OUVERTURE[
                    OuvertureAttestation(c.attestation_ouverture)
                ],
                "ouverte_le": c.attestation_ouverte_le,
                "jours_campagne": (
                    (c.fin_le - c.debut_le).days + 1 if c.debut_le and c.fin_le else None
                ),
            },
            "remuneree": c.remuneree,
            "prerequis": prerequis(c, activites),
        }
    return vue


def activite(a: Activite) -> dict[str, Any]:
    return {
        "id": a.id,
        "titre": a.titre,
        "nature": a.nature,
        "libelle_nature": LIBELLES_NATURE[NatureActivite(a.nature)],
        "jour": a.jour,
        "heure_debut": a.heure_debut,
        "heure_fin": a.heure_fin,
        "lieu": a.lieu,
        "responsable": a.responsable,
        "prevu": a.prevu,
        "places": a.places,
        "description": a.description,
        "observe": composer(a.observe, a.observe_petit),
        "preuve": a.preuve,
        "statut": a.statut,
        "libelle_statut": LIBELLES_ACTIVITE[StatutActivite(a.statut)],
        "partage_partenaire": a.partage_partenaire,
        "autorisation": a.autorisation,
        "libelle_autorisation": LIBELLES_AUTORISATION[Autorisation(a.autorisation)],
        "materiel": a.materiel,
        "secours": a.secours,
        "revision": a.revision,
    }


def activite_a_prendre(a: Activite, c: Campagne, libres: int) -> dict[str, Any]:
    """Pour un bénévole qui peut s'y inscrire : où, quand, avec qui, et les places qui restent."""
    return {
        "id": a.id,
        "campagne": c.reference,
        "nom_campagne": c.nom,
        "titre": a.titre,
        "libelle_nature": LIBELLES_NATURE[NatureActivite(a.nature)],
        "jour": a.jour,
        "heure_debut": a.heure_debut,
        "heure_fin": a.heure_fin,
        "lieu": a.lieu,
        "referent": a.responsable,
        "libres": libres,
    }


def _classe(type_: TypeMission) -> dict[str, Any]:
    famille, libelle = CLASSEMENT_MISSIONS[type_]
    return {
        "type": type_,
        "libelle_type": libelle,
        "famille": famille,
        "libelle_famille": LIBELLES_FAMILLE[famille],
    }


def _campagne_de_la_mission(c: Campagne) -> dict[str, Any]:
    return {
        "campagne": c.reference,
        "nom_campagne": c.nom,
        "theme": c.theme,
        "couleur": c.couleur,
        "commune": c.commune,
        "langues": c.langues,
        "ouverture_le": c.debut_le,
    }


def activite_du_catalogue(
    a: Activite, c: Campagne, organisateur: str, etat: str, libres: int, *, connecte: bool
) -> dict[str, Any]:
    """Une mission du catalogue. Sans compte, on lit ce qu'une affiche dirait : ni le lieu exact,
    ni le nom du référent."""
    return {
        "id": a.id,
        **_classe(TypeMission(a.nature)),
        "titre": a.titre,
        "description": a.description,
        **_campagne_de_la_mission(c),
        "organisateur": organisateur,
        "jour": a.jour,
        "fin": None,
        "heure_debut": a.heure_debut,
        "heure_fin": a.heure_fin,
        "etat": etat,
        "places": a.places,
        "libres": libres,
        "reseaux": [],
        "offres": [],
        "lieu": a.lieu if connecte else "",
        "referent": a.responsable if connecte else "",
    }


def publication_du_catalogue(
    p: PlanDigital,
    offres: Sequence[OffreDigitale],
    c: Campagne,
    organisateur: str,
    etat: str,
    *,
    connecte: bool,
) -> dict[str, Any]:
    """Une mission de publication : son titre, ses réseaux et ses jours. Le texte et les fichiers
    se lisent une fois inscrit."""
    return {
        "id": p.id,
        **_classe(TypeMission.PUBLICATION),
        "titre": titre_sans_reseau(offres[0].titre, offres[0].reseau),
        "description": offres[0].consignes if connecte else "",
        **_campagne_de_la_mission(c),
        "organisateur": organisateur,
        "jour": p.jour,
        "fin": p.fin,
        "heure_debut": None,
        "heure_fin": None,
        "etat": etat,
        "places": None,
        "libres": None,
        "reseaux": list(dict.fromkeys(nom_reseau(o.reseau) for o in offres)),
        "offres": [
            {
                "id": o.id,
                "nom_reseau": nom_reseau(o.reseau),
                "nom_format": FORMATS.get(o.format, o.format),
            }
            for o in offres
        ]
        if connecte
        else [],
        "max_choix": p.max_choix if p.mode_choix == ModeChoix.MULTIPLE else 1,
        "lieu": "",
        "referent": "",
    }


def campagne_du_catalogue(
    c: Campagne, organisateur: str, etat: str, missions: Mapping[str, int], ouvertes: int
) -> dict[str, Any]:
    """Une campagne en cours ou à venir, telle qu'on l'annonce : rien du cadrage interne.
    `missions` : combien elle en a, par type."""
    return {
        "reference": c.reference,
        "nom": c.nom,
        "theme": c.theme,
        "slogan": c.slogan,
        "objectif": c.objectif,
        "mode": c.mode,
        "couleur": c.couleur,
        "organisateur": organisateur,
        "region": c.region,
        "commune": c.commune,
        "langues": c.langues,
        "debut_le": c.debut_le,
        "fin_le": c.fin_le,
        "etat": etat,
        "recrute": c.recrutement_ouvert,
        "missions": sum(missions.values()),
        "missions_ouvertes": ouvertes,
        "types": [
            {**_classe(type_), "nombre": missions[type_]}
            for type_ in CLASSEMENT_MISSIONS
            if missions.get(type_)
        ],
    }


def affiche(a: Affiche, *, equipe: bool = False) -> dict[str, Any]:
    """Une publication de la page d'accueil. L'image a une adresse publique, choisie comme telle."""
    vue: dict[str, Any] = {
        "id": a.id,
        "genre": a.genre,
        "libelle_genre": LIBELLES_AFFICHE[GenreAffiche(a.genre)],
        "titre": a.titre,
        "texte": a.texte,
        "lien": a.lien,
        "libelle_lien": a.libelle_lien,
        "debut_le": a.debut_le,
        "image": (
            f"/api/v1/accueil/images/{a.id}?v={a.image_version}" if a.image_version else None
        ),
    }
    if equipe:
        vue |= {"visible": a.visible, "jusqu_au": a.jusqu_au, "revision": a.revision}
    return vue


def evenement(e: Evenement, c: Campagne, inscrits: int, *, inscrit: bool = False) -> dict[str, Any]:
    """Un événement tel que tout le monde le lit. Hors live, le lien pour rejoindre n'est donné
    qu'aux personnes inscrites ; ce qui s'est dit ne se lit qu'une fois l'événement tenu."""
    aujourd_hui = horloge.aujourd_hui()
    tenu = e.statut == StatutEvenement.TENU
    if e.statut == StatutEvenement.ANNULE:
        etat = "annule"
    elif tenu or e.jour < aujourd_hui:
        etat = "passe"
    else:
        etat = "complet" if e.places is not None and inscrits >= e.places else "ouvert"
    return {
        "id": e.id,
        "espace": e.espace,
        "libelle_espace": LIBELLES_ESPACE_EVENEMENT[EspaceEvenement(e.espace)],
        "genre": e.genre,
        "libelle_genre": LIBELLES_GENRE_EVENEMENT[GenreEvenement(e.genre)],
        "titre": e.titre,
        "description": e.description,
        "intervenant": e.intervenant,
        "partenaires": e.partenaires,
        "campagne": c.reference,
        "nom_campagne": c.nom,
        "couleur": c.couleur,
        "jour": e.jour,
        "heure_debut": e.heure_debut,
        "heure_fin": e.heure_fin,
        "lieu": e.lieu,
        "etat": etat,
        "libres": None if e.places is None else max(e.places - inscrits, 0),
        "inscrit": inscrit,
        "lien": e.lien if etat != "annule" and (inscrit or e.genre == GenreEvenement.LIVE) else "",
        "compte_rendu": e.compte_rendu if tenu else "",
        "rediffusion": e.rediffusion if tenu else "",
    }


def evenement_de_l_equipe(e: Evenement, c: Campagne, inscrits: int) -> dict[str, Any]:
    return {
        **evenement(e, c, inscrits),
        "lien": e.lien,
        "places": e.places,
        "inscrits": inscrits,
        "statut": e.statut,
        "libelle_statut": LIBELLES_EVENEMENT[StatutEvenement(e.statut)],
        "participants": composer(e.participants, e.participants_petit),
        "compte_rendu": e.compte_rendu,
        "rediffusion": e.rediffusion,
        "revision": e.revision,
    }


def rapport_public(r: RapportPublic, c: Campagne, organisateur: str) -> dict[str, Any]:
    return {
        "campagne": c.reference,
        "nom_campagne": c.nom,
        "theme": c.theme,
        "couleur": c.couleur,
        "commune": c.commune,
        "debut_le": c.debut_le,
        "fin_le": c.fin_le,
        "objectif": c.objectif,
        "organisateur": organisateur,
        "titre": r.titre,
        "recit": r.recit,
        "appris": r.appris,
        "reutiliser": r.reutiliser,
        "chiffres": r.chiffres,
        "publie_le": r.publie_le,
    }


def proposition_personnelle(p: Proposition) -> dict[str, Any]:
    """Ce que le partenaire a proposé, et la réponse reçue."""
    return {
        "id": p.id,
        "genre": p.genre,
        "libelle_apport": LIBELLES_PARTENARIAT[NaturePartenariat(p.nature)],
        "apport": p.apport,
        "nom": p.nom,
        "theme": p.theme,
        "objectif": p.objectif,
        "public": p.public,
        "commune": p.commune,
        "debut_le": p.debut_le,
        "fin_le": p.fin_le,
        "statut": p.statut,
        "libelle_statut": LIBELLES_PROPOSITION[StatutProposition(p.statut)],
        "reponse": p.reponse,
        "envoyee_le": p.cree_le,
        "revision": p.revision,
    }


def proposition(
    p: Proposition, structure: str, a: Activite | None, c: Campagne | None
) -> dict[str, Any]:
    """Avec la mission visée et la campagne : pour la structure elle-même et pour la direction."""
    return {
        **proposition_personnelle(p),
        "structure": structure,
        "campagne": c.reference if c else None,
        "nom_campagne": c.nom if c else "",
        "mission": (
            {
                "id": a.id,
                "titre": a.titre,
                "libelle_nature": LIBELLES_NATURE[NatureActivite(a.nature)],
                "jour": a.jour,
                "heure_debut": a.heure_debut,
                "heure_fin": a.heure_fin,
                "lieu": a.lieu,
            }
            if a
            else None
        ),
    }


def activite_partagee(a: Activite) -> dict[str, Any]:
    """Pour le partenaire : ni le responsable, ni la preuve."""
    return {
        "titre": a.titre,
        "libelle_nature": LIBELLES_NATURE[NatureActivite(a.nature)],
        "jour": a.jour,
        "heure_debut": a.heure_debut,
        "heure_fin": a.heure_fin,
        "lieu": a.lieu,
        "prevu": a.prevu,
        "observe": composer(a.observe, a.observe_petit),
        "libelle_statut": LIBELLES_ACTIVITE[StatutActivite(a.statut)],
    }


def contenu_approuve(c: Contenu, campagne_: Campagne) -> bool:
    """Le texte de cette version peut-il être remis aux bénévoles ?"""
    return bool(
        c.version_approuvee == c.version
        and c.valide_direction
        and (c.valide_medical or not campagne_.relecture_clinique_requise)
        and c.texte_publication.strip()
        # Retiré de la Bibliothèque : plus remis à personne.
        and c.retire_le is None
    )


def lien_du_compte(c: Contenu, reseau: str) -> str:
    """Le lien du compte de la structure sur ce réseau ; l'ancien lien unique seulement s'il mène
    à ce réseau : un bénévole TikTok ne reçoit pas le lien d'une chaîne WhatsApp."""
    return c.liens_comptes.get(reseau) or (c.lien if liens.est_du_reseau(c.lien, reseau) else "")


def comptes_pour(c: Contenu, reseau: str) -> list[str]:
    """Les comptes à identifier sur ce réseau : ceux de tous les réseaux, puis les siens."""
    return list(dict.fromkeys([*c.comptes.get("tous", []), *c.comptes.get(reseau, [])]))


def contenu(c: Contenu, campagne_: Campagne, diffuse_le: date | None = None) -> dict[str, Any]:
    """`diffuse_le` : le premier jour où les bénévoles l'ont reçu (`campagnes.diffusion`)."""
    return {
        "id": c.id,
        "titre": c.titre,
        "format": c.format,
        "canal": c.canal,
        "statut": c.statut,
        "libelle_statut": LIBELLES_CONTENU[
            StatutContenu.PUBLIE if diffuse_le else StatutContenu(c.statut)
        ],
        "diffuse_le": diffuse_le or c.publie_le,
        "texte_publication": c.texte_publication,
        "mots_cles": c.mots_cles,
        "legendes": dict(c.legendes),
        "comptes": {r: list(v) for r, v in c.comptes.items()},
        "liens_comptes": dict(c.liens_comptes),
        "lien": c.lien,
        "prevu_le": c.prevu_le,
        "publie_le": c.publie_le,
        "pretest": c.pretest,
        "valide_direction": c.valide_direction,
        "valide_medical": c.valide_medical,
        "relecteur": c.relecteur,
        "reference": c.reference,
        "version": c.version,
        "version_approuvee": c.version_approuvee,
        "approuve": contenu_approuve(c, campagne_),
        "approuve_le": c.approuve_le,
        "structure_id": c.structure_id,
        "retire_le": c.retire_le,
        "revision": c.revision,
    }


def element_bibliotheque(
    c: Contenu,
    campagne_: Campagne,
    chaine: str,
    fichiers_: list[dict[str, Any]],
    *,
    peut_retirer: bool,
) -> dict[str, Any]:
    """Un texte de la Bibliothèque, avec ses fichiers : ce qu'il faut pour le lire, le copier et
    le télécharger. Ni les versions, ni qui l'a validé, ni qui l'a déposé."""
    return {
        "id": c.id,
        "titre": c.titre,
        "texte_publication": c.texte_publication,
        "mots_cles": c.mots_cles,
        "lien": c.lien,
        "publie_le": c.approuve_le,
        "chaine_id": c.structure_id,
        "chaine": chaine,
        "en_attente": not contenu_approuve(c, campagne_),
        "fichiers": fichiers_,
        "peut_retirer": peut_retirer,
    }


def disponibilites(valeurs: Sequence[str]) -> list[dict[str, str]]:
    return [{"cle": v, "libelle": LIBELLES_DISPONIBILITE[Disponibilite(v)]} for v in valeurs]


def profil(p: Profil) -> dict[str, Any]:
    """Les huit champs de coordination, pour la coordination."""
    return {
        "id": p.id,
        "prenom": p.prenom,
        "nom": p.nom,
        "telephone": p.telephone,
        "zone": p.zone,
        "equipe": p.equipe,
        "disponibilites": list(p.disponibilites),
        "role": p.role,
        "statut_demande": p.statut_demande,
        "libelle_statut": LIBELLES_DEMANDE[StatutDemande(p.statut_demande)],
        "revision": p.revision,
    }


def classement_benevole(p: Profil, part: niveaux.Participation) -> dict[str, Any]:
    """Une ligne du classement : de quoi reconnaître et joindre le bénévole, et sa participation
    dans la campagne. Calculée, jamais enregistrée sur sa fiche."""
    return {
        "id": p.id,
        "prenom": p.prenom,
        "nom": p.nom,
        "telephone": p.telephone,
        "zone": p.zone,
        "equipe": p.equipe,
        "niveau": part.niveau,
        "libelle_niveau": niveaux.LIBELLES_NIVEAU[part.niveau],
        "points": part.points,
        "fiabilite": part.fiabilite,
        "terrain": part.terrain,
        "presences": part.presences,
        "absences": part.absences,
        "publications": part.digitales,
        "preuves": part.preuves,
        "preuves_relues": part.preuves_relues,
        "preuves_manquantes": part.preuves_manquantes,
        "derniere_activite": part.derniere,
        "a_relancer": part.raisons_de_relancer(),
    }


def benevole_du_jour(
    p: Profil, etat: str, titre: str, publie_le: datetime | None
) -> dict[str, Any]:
    """Où en est un bénévole aujourd'hui, pour l'équipe : de quoi le reconnaître et le joindre."""
    return {
        "id": p.id,
        "nom": f"{p.prenom} {p.nom}",
        "telephone": p.telephone,
        "zone": p.zone,
        "equipe": p.equipe,
        "etat": etat,
        "titre": titre,
        "publie_le": publie_le,
    }


def profil_personnel(p: Profil) -> dict[str, Any]:
    """Ce que le bénévole voit de sa propre fiche."""
    return {
        "prenom": p.prenom,
        "nom": p.nom,
        "telephone": p.telephone,
        "zone": p.zone,
        "equipe": p.equipe,
        "disponibilites": disponibilites(p.disponibilites),
        "role": p.role,
    }


def membre(m: Membre) -> dict[str, Any]:
    return {
        "id": m.id,
        "nom": m.nom,
        "role": m.role,
        "libelle_role": LIBELLES_ROLE[Role(m.role)],
        "toutes_campagnes": m.toutes_campagnes,
        "campagnes": sorted(c.reference for c in m.campagnes),
        "structure": {"id": m.structure.id, "nom": m.structure.nom} if m.structure else None,
        "profil_id": m.profil_id,
        "espaces": m.espaces,
        "statut": m.statut,
        "expire_le": m.expire_le,
        "expire": bool(m.expire_le and m.expire_le <= horloge.maintenant()),
    }


def fiche_trouvee(p: Profil) -> dict[str, Any]:
    """La fiche de l'annuaire qui porte le numéro du compte : ce qu'il faut pour la reconnaître."""
    return {
        "id": p.id,
        "prenom": p.prenom,
        "nom": p.nom,
        "zone": p.zone,
        "equipe": p.equipe,
        "statut_demande": p.statut_demande,
        "libelle_statut": LIBELLES_DEMANDE[StatutDemande(p.statut_demande)],
    }


def demande(
    d: DemandeAcces,
    *,
    propre: bool = False,
    campagne_: Campagne | None = None,
    trouvee: Profil | None = None,
) -> dict[str, Any]:
    """`propre` : la demande telle que la personne la relit. Sinon, pour qui l'examine : avec le
    numéro du compte et la fiche de l'annuaire qui porte ce numéro."""
    vue = {
        "id": d.id,
        "nom": d.nom,
        "type": d.type,
        "libelle_type": LIBELLES_TYPE_DEMANDE[TypeDemande(d.type)],
        "localite": d.localite,
        "campagne": (
            {"reference": campagne_.reference, "nom": campagne_.nom} if campagne_ else None
        ),
        "fiche": d.fiche,
        "majorite_declaree": d.majorite_declaree,
        "charte_version": d.charte_version,
        "statut": d.statut,
        "libelle_statut": LIBELLES_DEMANDE[StatutDemande(d.statut)],
        "revision": d.revision,
        "tentative": d.tentative,
        "envoyee_le": d.cree_le,
        "modifiee_le": d.modifie_le,
        "accord": {
            "notice_version": d.notice_version,
            "notice_empreinte": d.notice_empreinte,
            "le": d.consenti_le,
        },
        "decidee_le": d.decide_le,
        "note_decision": d.note_decision,
    }
    if not propre:
        vue["compte_id"] = d.compte_id
        vue["telephone"] = d.telephone
        vue["fiche_trouvee"] = fiche_trouvee(trouvee) if trouvee else None
    return vue


def affectation(a: Affectation, p: Profil | None = None) -> dict[str, Any]:
    vue = {
        "id": a.id,
        "profil_id": a.profil_id,
        "genre": a.genre,
        "activite_id": a.activite_id,
        "plan_id": a.plan_id,
        "offre_id": a.offre_id,
        "titre": a.titre,
        "jour": a.jour,
        "heure_debut": a.heure_debut,
        "heure_fin": a.heure_fin,
        "referent": a.referent,
        "statut": a.statut,
        "libelle_statut": LIBELLES_MISSION[StatutMission(a.statut)],
        "presence": a.presence,
        "libelle_presence": LIBELLES_PRESENCE[Presence(a.presence)],
        "heures": float(a.heures) if a.heures is not None else None,
        "reponse": a.reponse,
        "repondu_le": a.repondu_le,
        "revision": a.revision,
    }
    if p is not None:
        vue["benevole"] = f"{p.prenom} {p.nom}"
    return vue


def peut_repondre(a: Affectation, c: Campagne) -> bool:
    return c.cycle not in FERMEES and a.statut in (
        StatutMission.PROPOSEE,
        StatutMission.ACCEPTEE,
        StatutMission.BRIEFEE,
    )


def ligne_parcours(
    ident: UUID,
    c: Campagne,
    titre: str,
    jour: date | None,
    terrain: bool,
    nature: str | None,
    reseau: str | None,
    resultat: str,
    libelle_resultat: str,
    points: int,
) -> dict[str, Any]:
    """Une mission dans l'historique du bénévole : ce qu'elle était et ce qu'elle a rapporté."""
    return {
        "id": ident,
        "campagne": c.reference,
        "nom_campagne": c.nom,
        "titre": titre,
        "jour": jour,
        "genre": "terrain" if terrain else "digitale",
        "libelle_genre": (
            LIBELLES_NATURE[NatureActivite(nature or "terrain")]
            if terrain
            else f"Publication · {nom_reseau(reseau or '')}"
        ),
        "resultat": resultat,
        "libelle_resultat": libelle_resultat,
        "points": points,
    }


def mission(a: Affectation, c: Campagne, lieu: str, nature: str = "terrain") -> dict[str, Any]:
    """Mission de terrain, pour le bénévole à qui elle est confiée."""
    return {
        "id": a.id,
        "campagne": c.reference,
        "nom_campagne": c.nom,
        "titre": a.titre,
        "nature": nature,
        "libelle_nature": LIBELLES_NATURE[NatureActivite(nature)],
        "jour": a.jour,
        "heure_debut": a.heure_debut,
        "heure_fin": a.heure_fin,
        "lieu": lieu,
        "referent": a.referent,
        "statut": a.statut,
        "libelle_statut": LIBELLES_MISSION[StatutMission(a.statut)],
        "libelle_presence": LIBELLES_PRESENCE[Presence(a.presence)],
        "reponse": a.reponse,
        "peut_repondre": peut_repondre(a, c),
        "revision": a.revision,
    }


def titre_sans_reseau(titre: str, reseau: str) -> str:
    """« Le dépistage · TikTok » → « Le dépistage » : à l'écran, le réseau se dit à côté."""
    return titre.removesuffix(f" · {nom_reseau(reseau)}")


def offre(o: OffreDigitale, c: Contenu, campagne_: Campagne, *, equipe: bool) -> dict[str, Any]:
    approuvee = contenu_approuve(c, campagne_) and c.version == o.contenu_version
    vue = {
        "id": o.id,
        "titre": titre_sans_reseau(o.titre, o.reseau),
        "reseau": o.reseau,
        "nom_reseau": nom_reseau(o.reseau),
        "format": o.format,
        "nom_format": FORMATS.get(o.format, o.format),
        "consignes": o.consignes,
        "lien_ressource": o.lien_ressource,
        "texte_publication": c.texte_publication if approuvee else "",
        "mots_cles": c.mots_cles if approuvee else "",
        # La légende faite pour ce réseau (le texte à publier, s'il n'y en a pas) et les comptes
        # à identifier sur ce réseau : le bénévole n'a rien à adapter.
        "legende": (c.legendes.get(o.reseau) or c.texte_publication) if approuvee else "",
        "comptes": comptes_pour(c, o.reseau) if approuvee else [],
        # Le lien du compte de la structure sur ce réseau (chaîne WhatsApp, page Facebook) :
        # ajouté à la légende, pour que ceux qui voient la publication suivent le compte.
        "lien_page": lien_du_compte(c, o.reseau) if approuvee else "",
        # Le compte TikTok de la structure : sur un statut WhatsApp (qui rend le lien cliquable)
        # et quand le bénévole relaie sur WhatsApp une vidéo faite pour un réseau qu'il n'a pas.
        "lien_tiktok": lien_du_compte(c, "tiktok") if approuvee else "",
        "mesures": [{"cle": m, "libelle": MESURES[m]} for m in mesures_admises(o.reseau, o.format)],
        "lien_possible": (o.reseau, o.format) not in SANS_LIEN,
    }
    if equipe:
        vue |= {
            "contenu_id": o.contenu_id,
            "contenu_version": o.contenu_version,
            "contenu_titre": c.titre,
            "contenu_valide": approuvee,
        }
    return vue


# Ce que vit un plan à l'instant : son statut, lu avec sa programmation et l'horloge.
ETATS_PLAN = {
    "brouillon": "Brouillon",
    "a_valider": "À valider",
    "programme": "Programmé",
    "ouvert": "Ouvert",
    "ferme": "Fermé",
}


def dernier_jour(p: PlanDigital) -> date:
    """Le dernier jour où la mission se prend : son jour, ou la fin d'une longue durée."""
    return p.fin or p.jour


def couvre(p: PlanDigital, jour: date) -> bool:
    return p.jour <= jour <= dernier_jour(p)


# Les horaires d'une mission digitale, à l'heure de Bamako (UTC), quand rien d'autre n'est choisi.
# Les missions se suivent de jour en jour : l'une ouvre à 10 h, ne prend plus de choix à 22 h, et
# ses rapports sont acceptés jusqu'à 10 h le lendemain, juste avant l'ouverture de la suivante.
HEURE_OUVERTURE = time(10, 0)  # l'heure proposée quand on programme une mission
HEURE_FERMETURE = time(22, 0)
HEURE_FIN_RAPPORTS = time(10, 0)
DELAI_RAPPORTS = timedelta(days=1)


def fermeture(p: PlanDigital) -> datetime:
    """L'instant à partir duquel la mission ne prend plus de choix : l'heure choisie, sinon
    22 h son dernier jour."""
    if p.ferme_le is not None:
        return p.ferme_le
    return datetime.combine(dernier_jour(p), HEURE_FERMETURE, tzinfo=UTC)


def etat_plan(p: PlanDigital, maintenant: datetime | None = None) -> str:
    """« programme » : publié, pas encore ouvert ; « ferme » : fermé à la main, passé son heure
    de fermeture (22 h par défaut) ou passé son dernier jour ; « ouvert » sinon."""
    if p.statut in (StatutPlan.BROUILLON, StatutPlan.A_VALIDER):
        return str(p.statut)
    instant = maintenant or horloge.maintenant()
    if p.statut == StatutPlan.FERME or instant >= fermeture(p) or dernier_jour(p) < instant.date():
        return "ferme"
    if p.ouvre_le is not None and instant < p.ouvre_le:
        return "programme"
    return "ouvert"


def fin_des_rapports(p: PlanDigital) -> datetime:
    """L'instant jusqu'auquel un bénévole envoie sa preuve (heure de Bamako, c'est-à-dire UTC) :
    sans date choisie, 10 h le lendemain du dernier jour de la mission. Qui publie le soir garde
    la nuit et le début de matinée pour envoyer sa preuve."""
    if p.rapports_jusquau is not None:
        return p.rapports_jusquau
    # Une heure de fermeture choisie après le dernier jour repousse d'autant la fin des
    # rapports : un bénévole qui prend une publication peut toujours en envoyer la preuve.
    jour = max(dernier_jour(p), fermeture(p).astimezone(UTC).date())
    return datetime.combine(jour + DELAI_RAPPORTS, HEURE_FIN_RAPPORTS, tzinfo=UTC)


def rapports_ouverts(p: PlanDigital, maintenant: datetime | None = None) -> bool:
    return (maintenant or horloge.maintenant()) <= fin_des_rapports(p)


def plan(p: PlanDigital, offres: list[dict[str, Any]]) -> dict[str, Any]:
    etat = etat_plan(p)
    return {
        "id": p.id,
        "jour": p.jour,
        "fin": p.fin,
        "longue_duree": p.fin is not None and p.fin > p.jour,
        "structure_id": p.structure_id,
        "auteur_role": p.auteur_role,
        "libelle_auteur": LIBELLES_ROLE.get(Role(p.auteur_role), "") if p.auteur_role else "",
        "valide_le": p.valide_le,
        "mode_choix": p.mode_choix,
        "max_choix": p.max_choix,
        "statut": p.statut,
        "libelle_statut": LIBELLES_PLAN[StatutPlan(p.statut)],
        "ouvre_le": p.ouvre_le,
        # L'heure de fermeture choisie (vide : la règle par défaut), puis celle qui s'applique.
        "ferme_le": p.ferme_le,
        "fermeture": fermeture(p),
        # La date choisie (vide : la règle par défaut), puis la date qui s'applique.
        "rapports_choisis": p.rapports_jusquau,
        "rapports_jusquau": fin_des_rapports(p),
        "rapports_ouverts": rapports_ouverts(p),
        "etat": etat,
        "libelle_etat": ETATS_PLAN[etat],
        "revision": p.revision,
        "offres": offres,
    }


def objectif(o: ObjectifDigital) -> dict[str, Any]:
    return {
        "reseau": o.reseau,
        "format": o.format,
        "mesure": o.mesure,
        "cible": o.cible,
        "source": o.source,
    }


def releve(r: ReleveDigital, *, equipe: bool) -> dict[str, Any]:
    vue = {
        "id": r.id,
        "affectation_id": r.affectation_id,
        "publie_le": r.publie_le,
        "observe_le": r.observe_le,
        "lien_publication": r.lien_publication,
        "mesures": r.mesures,
        "compte_rendu": r.compte_rendu,
        "capture": r.capture_id is not None,
        "statut": r.statut,
        "libelle_statut": LIBELLES_RELEVE[StatutReleve(r.statut)],
        "motif_revue": r.motif_revue,
        "libelle_motif": LIBELLES_MOTIF[MotifRevue(r.motif_revue)],
        "revision": r.revision,
        "soumis_le": r.soumis_le,
        "relu_le": r.relu_le,
    }
    if equipe:
        vue["approuve"] = r.approuve
    return vue


def signalement(
    s: Signalement, c: Campagne, *, auteur: str | None = None, activite_: str = ""
) -> dict[str, Any]:
    """`auteur` : le nom de qui signale, pour le pilotage seulement."""
    vue = {
        "id": s.id,
        "campagne": c.reference,
        "nom_campagne": c.nom,
        "nature": s.nature,
        "libelle_nature": LIBELLES_SIGNALEMENT[NatureSignalement(s.nature)],
        "message": s.message,
        "activite": activite_,
        "statut": s.statut,
        "libelle_statut": LIBELLES_SUIVI[StatutSignalement(s.statut)],
        "reponse": s.reponse,
        "envoye_le": s.cree_le,
        "traite_le": s.traite_le,
        "revision": s.revision,
    }
    if auteur is not None:
        vue["auteur"] = auteur
    return vue


def action(a: Action, titres: Mapping[UUID, str] | None = None) -> dict[str, Any]:
    """`titres` : ceux des actions de la campagne, pour dire ce que celle-ci attend."""
    return {
        "id": a.id,
        "position": a.position,
        "titre": a.titre,
        "phase": a.phase,
        "libelle_phase": LIBELLES_PHASE[Phase(a.phase)],
        "responsable": a.responsable,
        "echeance": a.echeance,
        "statut": a.statut,
        "libelle_statut": LIBELLES_ACTION[StatutAction(a.statut)],
        "depend_de": a.depend_de,
        "attend": (titres or {}).get(a.depend_de, "") if a.depend_de else "",
        "preuve": a.preuve,
        "blocage": a.blocage,
        "en_retard": bool(
            a.echeance and a.echeance < horloge.aujourd_hui() and a.statut in ACTIONS_OUVERTES
        ),
        "revision": a.revision,
    }


def risque(r: Risque) -> dict[str, Any]:
    return {
        "id": r.id,
        "titre": r.titre,
        "probabilite": r.probabilite,
        "libelle_probabilite": LIBELLES_GRAVITE[Gravite(r.probabilite)],
        "gravite": r.gravite,
        "libelle_gravite": LIBELLES_GRAVITE[Gravite(r.gravite)],
        "parade": r.parade,
        "responsable": r.responsable,
        "statut": r.statut,
        "libelle_statut": LIBELLES_RISQUE[StatutRisque(r.statut)],
        "revision": r.revision,
    }


def fichier(
    f: Fichier,
    contenu_: Contenu | None = None,
    *,
    equipe: bool = True,
    miniature: Fichier | None = None,
    efface_le: datetime | None = None,
) -> dict[str, Any]:
    """`equipe` : la coordination voit le rangement et les réglages ; un bénévole ou un
    partenaire, seulement de quoi reconnaître et télécharger le fichier. Une vidéo dit sa
    miniature, et, la campagne clôturée, le jour où elle s'efface du serveur."""
    vue: dict[str, Any] = {
        "id": f.id,
        "nom": f.nom,
        "categorie": f.categorie,
        "libelle_categorie": LIBELLES_FICHIER[CategorieFichier(f.categorie)],
        "type": f.type_mime,
        "taille": f.taille,
        "contenu": contenu_.titre if contenu_ else "",
        "cibles": list(f.cibles),
        "libelles_cibles": [CIBLES.get(c, c) for c in f.cibles],
        "jour": f.jour,
        "miniature": (
            {"id": miniature.id, "nom": miniature.nom, "taille": miniature.taille}
            if miniature
            else None
        ),
        "efface_le": efface_le,
    }
    if equipe:
        vue |= {
            "contenu_id": f.contenu_id,
            # Le début de l'empreinte SHA-256 : de quoi vérifier qu'un fichier reçu est le bon.
            "empreinte": f.empreinte[:16],
            "pour_benevoles": f.pour_benevoles,
            "pour_partenaires": f.pour_partenaires,
            "depose_le": f.cree_le,
            "revision": f.revision,
            "largeur": f.largeur,
            "hauteur": f.hauteur,
        }
    return vue


def ligne_budget(ligne: LigneBudget) -> dict[str, Any]:
    return {
        "id": ligne.id,
        "poste": ligne.poste,
        "categorie": ligne.categorie,
        "libelle_categorie": LIBELLES_POSTE[PosteBudget(ligne.categorie)],
        "prevu": ligne.prevu,
        "engage": ligne.engage,
        "paye": ligne.paye,
        "reste_a_payer": max(ligne.engage - ligne.paye, 0),
        "depasse": ligne.engage > ligne.prevu,
        "note": ligne.note,
        "revision": ligne.revision,
    }


def partenariat(p: Partenariat, structure_: Structure) -> dict[str, Any]:
    return {
        "id": p.id,
        "structure_id": p.structure_id,
        "structure": structure_.nom,
        "nature": p.nature,
        "libelle_nature": LIBELLES_PARTENARIAT[NaturePartenariat(p.nature)],
        "objet": p.objet,
        "montant_demande": p.montant_demande,
        "montant_promis": p.montant_promis,
        "montant_recu": p.montant_recu,
        "statut": p.statut,
        "libelle_statut": LIBELLES_SUIVI_PARTENARIAT[StatutPartenariat(p.statut)],
        "prochaine_action": p.prochaine_action,
        "echeance": p.echeance,
        "a_relancer": bool(
            p.echeance and p.echeance < horloge.aujourd_hui() and p.statut in PARTENARIATS_OUVERTS
        ),
        "contrepartie": p.contrepartie,
        "contrepartie_rendue": p.contrepartie_rendue,
        "repondu_le": p.repondu_le,
        "revision": p.revision,
    }


def partenariat_partage(p: Partenariat) -> dict[str, Any]:
    """Pour le partenaire lui-même : ce qu'il apporte et ce qui lui est dû ; ni la prochaine
    action de l'équipe, ni les autres partenaires. Tant que sa réponse est attendue, il voit aussi
    le montant qu'on lui demande."""
    attendue = p.statut == StatutPartenariat.DEMANDE
    return {
        "id": p.id,
        "revision": p.revision,
        "reponse_attendue": attendue,
        "montant_demande": p.montant_demande if attendue else None,
        "libelle_nature": LIBELLES_PARTENARIAT[NaturePartenariat(p.nature)],
        "objet": p.objet,
        "montant_promis": p.montant_promis,
        "montant_recu": p.montant_recu,
        "libelle_statut": LIBELLES_SUIVI_PARTENARIAT[StatutPartenariat(p.statut)],
        "contrepartie": p.contrepartie,
        "contrepartie_rendue": p.contrepartie_rendue,
    }


def _en_clair(valeur: Any) -> str:
    """Une valeur de détail du journal, lisible : jamais une structure brute à l'écran."""
    if valeur is None:
        return ""
    if isinstance(valeur, bool):
        return "oui" if valeur else "non"
    if isinstance(valeur, (list, tuple)):
        return ", ".join(_en_clair(v) for v in valeur)[:300]
    if isinstance(valeur, dict):
        return ", ".join(f"{k} : {_en_clair(v)}" for k, v in sorted(valeur.items()))[:300]
    return str(valeur)[:300]


def entree_journal(e: JournalAudit, qui: str, noms: Mapping[str, str]) -> dict[str, Any]:
    """Une ligne du journal d'audit, pour le propriétaire : qui, quoi, sur quelle fiche, quand.
    Sans l'adresse IP, qui reste à l'exploitant ; une entrée ne porte jamais le contenu d'une
    fiche (voir `acces.tracer`). `noms` : le nom actuel des fiches citées par leur identifiant,
    lu au moment de l'affichage ; rien n'en est gardé dans le journal."""
    details = dict(e.details or {})
    role = str(details.pop("role", "") or "")
    reference = str(details.pop("campagne", "") or "")
    if not reference and e.objet_type == "campagne":
        reference = e.objet_id or ""
    return {
        "id": e.id,
        "le": e.cree_le,
        "action": e.action,
        "libelle": LIBELLES_JOURNAL.get(e.action, e.action),
        "objet_type": e.objet_type or "",
        "objet": e.objet_id or "",
        "nom_objet": noms.get(e.objet_id or "", ""),
        "campagne": reference,
        "nom_campagne": noms.get(reference, ""),
        "qui": qui,
        "role": role,
        "libelle_role": LIBELLES_ROLE[Role(role)] if role in Role else "",
        "details": [
            {"cle": cle, "valeur": noms.get(str(valeur)) or _en_clair(valeur)}
            for cle, valeur in sorted(details.items())
        ],
    }
