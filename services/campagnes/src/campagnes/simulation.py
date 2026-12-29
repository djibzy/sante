"""Les exemples de la simulation (socle.simulation) : une campagne en cours avec sa mission du jour,
son budget, un partenaire et une petite équipe. Tout est inventé, sans aucune donnée de santé."""

from datetime import UTC, datetime, time, timedelta
from io import BytesIO
from typing import Any

from PIL import Image, ImageDraw
from sqlalchemy import select

from campagnes import horloge
from campagnes.models import Base, Campagne, Membre, Profil, Structure
from campagnes.referentiel import Espace, Role, StatutDemande
from socle.personnages import identifiant, personnage
from socle.simulation import Exemples, Graine, numero_fictif

API = "/api/v1"
TEXTE = "De l'eau, du savon, 40 secondes. Un geste simple à partager. (Exemple de simulation.)"


def _affiche() -> bytes:
    image = Image.new("RGB", (1080, 1080), "#0f5c55")
    dessin = ImageDraw.Draw(image)
    dessin.rounded_rectangle((90, 90, 990, 990), 60, fill="#f7f3e8")
    for y, texte, taille in ((400, "Lavons-nous", 120), (540, "les mains", 120),
                             (720, "Affiche d'exemple", 50)):  # fmt: skip
        dessin.text((540, y), texte, fill="#0f5c55", anchor="mm", font_size=taille)
    sortie = BytesIO()
    image.save(sortie, "PNG")
    return sortie.getvalue()


async def _membres(graine: Graine, reference: str, structure: Structure) -> None:
    """Les droits de chaque personnage viennent d'ici, comme ceux d'une vraie équipe."""

    def fiche(cle: str, prenom: str, telephone: str) -> Profil:
        return Profil(
            id=identifiant("campagnes", "profil", cle),
            prenom=prenom,
            nom="Exemple",
            telephone=telephone,
            zone="Quartier Exemple",
            equipe="Équipe Exemple",
            disponibilites=["matin", "week_end"],
            role="Animation",
            statut_demande=StatutDemande.APPROUVEE,
        )

    def membre(cle: str, role: Role, **autres: Any) -> Membre:
        qui = personnage("campagnes", cle)
        assert qui is not None
        return Membre(compte_id=qui.id, nom=qui.nom, role=role, **autres)

    benevole = personnage("campagnes", "benevole")
    assert benevole is not None
    async with graine.session() as session:
        campagne = await session.scalar(
            select(Campagne).where(Campagne.numero == int(reference.rpartition("-")[2]))
        )
        assert campagne is not None
        lui = fiche("benevole", "Moussa", benevole.telephone)
        autres = [
            fiche(f"autre{n}", prenom, numero_fictif(n))
            for n, prenom in enumerate(("Assitan", "Modibo", "Nana"), 1)
        ]
        session.add_all([structure, lui, *autres])
        await session.flush()
        session.add_all(
            [
                membre("benevole", Role.BENEVOLE, profil_id=lui.id, campagnes=[campagne]),
                membre("partenaire", Role.PARTENAIRE, structure_id=structure.id,
                       campagnes=[campagne]),
                membre("responsable", Role.RESPONSABLE, campagnes=[campagne]),
                membre("tresorier", Role.DIRECTION, espaces=[Espace.BUDGET], campagnes=[campagne]),
                membre("direction", Role.DIRECTION, toutes_campagnes=True),
                *(
                    Membre(
                        compte_id=identifiant("campagnes", "compte", str(n)),
                        nom=f"{a.prenom} Exemple",
                        role=Role.BENEVOLE,
                        profil_id=a.id,
                        campagnes=[campagne],
                    )
                    for n, a in enumerate(autres)
                ),
            ]
        )  # fmt: skip


async def remplir(graine: Graine) -> None:
    aujourdhui = horloge.aujourd_hui()
    demain = aujourdhui + timedelta(days=1)

    async def faire(methode: str, chemin: str, **options: Any) -> Any:
        return await graine.appeler("proprietaire", methode, f"{API}{chemin}", **options)

    cadrage = {
        "nom": "Mains propres (exemple)",
        "theme": "Hygiène des mains",
        "mode": "mixte",
        "commune": "Bamako",
        "lieux": "Quartier Exemple",
        "public": "Les familles du quartier",
        "debut_le": (aujourdhui - timedelta(days=5)).isoformat(),
        "fin_le": (aujourdhui + timedelta(days=25)).isoformat(),
        "objectif": "Faire connaître le lavage des mains dans le quartier (exemple)",
        "canaux": ["Facebook", "WhatsApp"],
    }
    ca = await faire("POST", "/campagnes", json=cadrage)
    ref = ca["reference"]
    ici = f"/campagnes/{ref}"
    structure = Structure(
        id=identifiant("campagnes", "structure"), nom="Fondation Exemple", type="Fondation"
    )
    await _membres(graine, ref, structure)

    seances = [
        await faire(
            "POST",
            f"{ici}/activites",
            json={
                "titre": titre,
                "jour": jour.isoformat(),
                "heure_debut": "09:00",
                "heure_fin": "11:00",
                "lieu": "Place Exemple",
                "responsable": "Fanta Exemple",
                "prevu": 60,
            },
        )
        for titre, jour in (
            ("Causerie au marché (exemple)", demain),
            ("Stand à l'école (exemple)", aujourdhui + timedelta(days=6)),
        )
    ]
    ca = await faire(
        "PUT",
        f"{ici}/validations",
        json={
            "validation_medicale": True,
            "validation_direction": True,
            "validation_structure": True,
            "relecteur_clinique": "Dr Exemple",
            "reference_validations": "Accord inventé pour la simulation",
            "revision_attendue": ca["revision"],
        },
    )
    for cycle in ("pret", "en_cours"):
        ca = await faire(
            "POST", f"{ici}/cycle", json={"cycle": cycle, "revision_attendue": ca["revision"]}
        )
    ca = await faire(
        "PATCH",
        ici,
        json={
            **cadrage,
            "portail_partenaire": True,
            "recrutement_ouvert": True,
            "revision_attendue": ca["revision"],
        },
    )

    contenu = await faire(
        "POST",
        f"{ici}/contenus",
        json={
            "titre": "Se laver les mains (exemple)",
            "format": "Visuel",
            "canal": "Facebook",
            "texte_publication": TEXTE,
        },
    )
    contenu = await faire(
        "POST",
        f"/contenus/{contenu['id']}/validation",
        json={
            "valide_direction": True,
            "valide_medical": True,
            "relecteur": "Dr Exemple",
            "reference": "Accord inventé",
            "revision_attendue": contenu["revision"],
        },
    )
    await faire(
        "POST",
        f"{ici}/contenus",
        json={
            "titre": "Une idée à compléter (exemple)",
            "format": "Vidéo",
            "canal": "TikTok",
            "texte_publication": "",
        },
    )
    await faire(
        "POST",
        f"{ici}/digital/plans",
        json={
            "jour": aujourdhui.isoformat(),
            "fin": demain.isoformat(),
            "statut": "publie",
            # Ouverte à toute heure, et jusqu'à demain soir : il y a toujours de quoi essayer.
            "ouvre_le": datetime.combine(aujourdhui, time(0), tzinfo=UTC).isoformat(),
            "ferme_le": datetime.combine(demain, time(23, 59), tzinfo=UTC).isoformat(),
            "offres": [
                {
                    "titre": f"Publier sur {nom}",
                    "reseau": reseau,
                    "format": format_,
                    "consignes": "Publiez l'affiche avec le texte validé. (Simulation.)",
                    "contenu_id": contenu["id"],
                    "contenu_version": contenu["version"],
                }
                for reseau, nom, format_ in (
                    ("facebook", "Facebook", "publication"),
                    ("whatsapp", "WhatsApp", "statut"),
                )
            ],
        },
    )
    await faire(
        "POST",
        f"{ici}/affectations",
        json={
            "profil_id": str(identifiant("campagnes", "profil", "benevole")),
            "activite_id": seances[0]["id"],
            "titre": "Accueil des participants",
            "jour": seances[0]["jour"],
            "heure_debut": "08:30",
            "heure_fin": "11:30",
            "referent": "Fanta Exemple",
        },
    )
    await faire(
        "POST",
        f"{ici}/fichiers",
        files={"fichier": ("affiche-exemple.png", _affiche(), "image/png")},
        data={"atteste": "true", "pour_benevoles": "true", "pour_partenaires": "true"},
    )
    for poste, prevu, paye in (("Affiches (exemple)", 50_000, 30_000), ("Savon", 40_000, 0)):
        await faire("POST", f"{ici}/budget", json={"poste": poste, "prevu": prevu, "paye": paye})
    await faire(
        "POST",
        f"{ici}/partenariats",
        json={
            "structure_id": str(structure.id),
            "objet": "Soutien aux affiches (exemple)",
            "montant_demande": 50_000,
        },
    )
    await faire(
        "POST",
        f"{ici}/evenements",
        json={
            "espace": "formation",
            "genre": "webinaire",
            "titre": "Parlons hygiène des mains (exemple)",
            "description": "Un rendez-vous inventé pour essayer l'inscription.",
            "intervenant": "Dr Exemple",
            "jour": (aujourdhui + timedelta(days=4)).isoformat(),
            "heure_debut": "18:00",
            "heure_fin": "19:00",
            "lieu": "En ligne",
            "lien": "https://example.org/rendez-vous",
            "statut": "annonce",
        },
    )


EXEMPLES = Exemples(
    outil="campagnes",
    metadata=Base.metadata,
    remplir=remplir,
    dossiers=("dossier_fichiers",),
)
