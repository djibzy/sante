"""Les exemples de la simulation (socle.simulation) : des soignants, des offres, un canal. Tout est
inventé ; le « diplôme » à vérifier est une image qui dit qu'elle est un exemple."""

import hashlib
from datetime import UTC, date, datetime, timedelta
from io import BytesIO
from typing import Any
from uuid import UUID

from PIL import Image, ImageDraw
from pydantic import SecretStr

from professionnels.models import (
    Annonce,
    Base,
    Inscrit,
    MembreEquipe,
    Message,
    Photo,
    Profil,
    Reglages,
    RoleMembre,
    StatutAnnonce,
    StatutProfil,
    TypeAnnonce,
)
from professionnels.schemas import NOTICE_VERSION
from socle.ids import uuid7
from socle.personnages import identifiant, personnage
from socle.simulation import Exemples, Graine, numero_fictif

# Les photos d'exemple sont chiffrées comme les vraies, avec une clé qui n'est pas la leur.
CLE_EXEMPLE = hashlib.sha256(b"professionnels: simulation").hexdigest()


def _diplome() -> bytes:
    image = Image.new("RGB", (1000, 700), "#f7f3e8")
    dessin = ImageDraw.Draw(image)
    dessin.rectangle((30, 30, 970, 670), outline="#8a7a4a", width=6)
    dessin.text((500, 300), "EXEMPLE", fill="#8a7a4a", anchor="mm", font_size=90)
    dessin.text(
        (500, 400), "Diplôme inventé pour la simulation", fill="#4a4a4a", anchor="mm", font_size=36
    )
    sortie = BytesIO()
    image.save(sortie, "JPEG", quality=85)
    return sortie.getvalue()


async def remplir(graine: Graine) -> None:
    maintenant = datetime.now(UTC)
    aujourdhui = date.today()
    membre = personnage("professionnels", "membre")
    gestion = personnage("professionnels", "gestion")
    moderateur = personnage("professionnels", "moderateur")
    employeur = personnage("professionnels", "employeur")
    assert membre and gestion and moderateur and employeur

    def profil(cle: str, compte: UUID, nom: str, metier: str, **autres: Any) -> Profil:
        valeurs: dict[str, Any] = {
            "statut": StatutProfil.VALIDE,
            "decide_le": maintenant - timedelta(days=10),
            "decide_par": moderateur.id,
            **autres,
        }
        return Profil(
            id=identifiant("professionnels", "profil", cle),
            compte_id=compte,
            nom=nom,
            metier=metier,
            lieu_travail="Centre Exemple",
            service="Service Exemple",
            ville="Bamako",
            demande_le=maintenant - timedelta(days=1),
            notice_version=NOTICE_VERSION,
            notice_acceptee_le=maintenant,
            **valeurs,
        )

    elle = profil("membre", membre.id, membre.nom, "infirmier", alertes_emploi=True)
    collegue = profil(
        "collegue", identifiant("professionnels", "compte", "collegue"),
        "Lassana Exemple", "sage_femme",
        disponible_le=maintenant, disponible_contact=numero_fictif(1),
    )  # fmt: skip
    a_verifier = profil(
        "a_verifier", identifiant("professionnels", "compte", "a_verifier"),
        "Bintou Exemple", "infirmier",
        statut=StatutProfil.EN_ATTENTE, decide_le=None, decide_par=None, numero_ordre="EXEMPLE-1",
    )  # fmt: skip

    def annonce(cle: str, type_: TypeAnnonce, titre: str, **autres: Any) -> Annonce:
        valeurs: dict[str, Any] = {
            "statut": StatutAnnonce.PUBLIEE,
            "publiee_le": maintenant - timedelta(days=2),
            "date_limite": aujourdhui + timedelta(days=20),
            "metiers": [],
            **autres,
        }
        return Annonce(
            id=identifiant("professionnels", "annonce", cle),
            type=type_,
            titre=titre,
            structure="Clinique Exemple",
            lieu="Bamako",
            description="Annonce inventée pour la simulation : ne pas y répondre.",
            contact=numero_fictif(2),
            **valeurs,
        )

    attente: dict[str, Any] = {"statut": StatutAnnonce.PROPOSEE, "publiee_le": None}
    formation = annonce(
        "formation", TypeAnnonce.FORMATION, "Gestes de base (exemple)", publique=True,
        theme="soins", ville="Bamako", cout_fcfa=0, debut_le=aujourdhui + timedelta(days=30),
        fin_le=aujourdhui + timedelta(days=31), inscription_ici=True,
    )  # fmt: skip
    annonces = [
        annonce("emploi", TypeAnnonce.EMPLOI, "Infirmière ou infirmier de nuit (exemple)",
                contrat="CDD de 6 mois"),
        formation,
        annonce("a_relire", TypeAnnonce.EMPLOI, "Sage-femme (exemple à relire)", contrat="CDI",
                depose_par=employeur.id, depose_par_nom=employeur.nom, **attente),
    ]  # fmt: skip

    def message(auteur: Profil | None, texte: str, sujet: str = "", **autres: Any) -> Message:
        identite = uuid7()
        return Message(
            id=identite,
            auteur_id=auteur.id if auteur else None,
            texte=texte,
            sujet=sujet,
            **{"dernier_id": identite, **autres},
        )

    photo = Photo(id=uuid7(), profil_id=a_verifier.id)
    photo.contenu = graine.app.state.coffre.fermer(_diplome(), photo.id)
    premier = message(collegue, "Bonjour à tous, qui a déjà suivi cette formation ?", "Formations")
    reponse = message(elle, "Moi, l'an dernier. Je vous raconte.", reponse_a=premier.id)
    premier.dernier_id = reponse.id
    signale = message(collegue, "Un message signalé, pour essayer la modération.", "À modérer",
                      signale=True)  # fmt: skip

    async with graine.session() as session:
        session.add(
            Reglages(
                id=1,
                depots_ouverts=True,
                employeurs_ouverts=True,
                responsable="Simulation",
                contact="Simulation",
                regle_verification="Simulation : ouvrez la photo, puis décidez librement.",
            )
        )
        session.add_all([elle, collegue, a_verifier])
        await session.flush()
        session.add_all([photo, *annonces, premier, signale])
        await session.flush()
        session.add(reponse)
        session.add(
            Inscrit(
                annonce_id=formation.id,
                nom="Kadiatou Exemple",
                telephone=numero_fictif(3),
                cree_le=maintenant,
            )
        )
        session.add_all(
            MembreEquipe(compte_id=p.id, nom=p.nom, telephone=p.telephone, role=role)
            for p, role in (
                (gestion, RoleMembre.GESTION),
                (moderateur, RoleMembre.MODERATION),
            )
        )


EXEMPLES = Exemples(
    outil="professionnels",
    metadata=Base.metadata,
    remplir=remplir,
    reglages={"cle_diplomes": SecretStr(CLE_EXEMPLE)},
)
