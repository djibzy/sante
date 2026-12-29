"""Fiches des articles dessinés dans les outils (papeterie et objets), préparées pour la boutique.

Chaque fiche arrive cachée (``Produit.a_publier``) : le propriétaire la voit en mode aperçu, puis
la met en ligne quand il veut. Aucune n'a de prix : c'est à lui de le donner. Sans prix, elle
affiche « Prix donné avant de commencer » et se demande en devis. Un contenu médical, une mention
fiscale ou un calendrier se fait d'abord vérifier (``Produit.a_verifier``).

Une fiche existante (même adresse, ou même modèle d'outil) n'est jamais modifiée ni doublée.
"""

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from boutique.donnees_demo import MODELES_OUTIL
from boutique.donnees_demo import RAYONS as RAYONS_DEMO
from boutique.models import ImageProduit, Produit, Rayon

SOIGNANT = "faites relire son contenu par un soignant"
FISCAL = "faites vérifier les mentions de la facture auprès des impôts"
DATES = "vérifiez les dates et les jours fériés de l'année imprimée"
CARTES, BUREAU, SOINS, OBJETS = (
    "cartes-badges",
    "bureau-accueil",
    "fiches-carnets",
    "objets-a-offrir",
)
DELAI = 10

RAYONS = [
    {
        "slug": CARTES,
        "nom": "Cartes, badges et cachets",
        "univers": "papeterie",
        "position": 20,
        "description": "Cartes, badges et cachets au nom et au logo de votre structure.",
    },
    {
        "slug": BUREAU,
        "nom": "Bureau et accueil",
        "univers": "papeterie",
        "position": 21,
        "description": "Enveloppes, blocs, affiches et tickets, à votre image.",
    },
    {
        "slug": SOINS,
        "nom": "Fiches et carnets de soins",
        "univers": "papeterie",
        "position": 22,
        "description": "Fiches, carnets et cahiers des équipes de soins, à votre en-tête.",
    },
    {
        "slug": OBJETS,
        "nom": "Objets à offrir",
        "univers": "campagnes",
        "position": 23,
        "description": "Tasses, gourdes, sacs et objets à votre nom ou à votre logo.",
    },
]


@dataclass(frozen=True)
class Fiche:
    slug: str
    nom: str
    rayon: str
    resume: str
    modeles: tuple[str, ...]
    a_verifier: str | None = None
    en_tete: str | None = None
    feuillets: int | None = None
    poste: str = "impression"


def _p(
    document: str, nom: str, rayon: str, resume: str, a_verifier: str | None = None, *types: str
) -> Fiche:
    """Un document de la papeterie, tous types confondus ou seulement ceux donnés."""
    modeles = tuple(f"papeterie:{document}:{t}" for t in types) or (f"papeterie:{document}",)
    return Fiche(
        "-".join(("papeterie", document, *types[:1])).lower(),
        nom,
        rayon,
        resume,
        modeles,
        a_verifier,
    )


def _deja(slug: str, nom: str, rayon: str, resume: str, **autres: str | int) -> Fiche:
    """Papeterie du catalogue de démonstration, créée seulement si elle manque."""
    return Fiche(slug, nom, rayon, resume, tuple(MODELES_OUTIL[slug]), **autres)  # type: ignore[arg-type]


def _objet(
    objet: str, nom: str, resume: str, rayon: str = OBJETS, poste: str = "impression"
) -> Fiche:
    return Fiche(f"{objet}-a-votre-nom", nom, rayon, resume, (f"mockups:{objet}",), poste=poste)


FICHES: list[Fiche] = [
    # Papeterie courante
    _deja(
        "cartes-de-visite",
        "Cartes de visite",
        "papier-en-tete",
        "Boîte de 100 cartes, recto verso.",
        en_tete="structure",
    ),
    _deja(
        "papier-a-en-tete",
        "Papier à en-tête A4",
        "papier-en-tete",
        "Ramette de 500 feuilles à votre en-tête.",
        en_tete="structure",
    ),
    _deja(
        "carnet-de-recus",
        "Carnet de reçus",
        "carnets-a-souches",
        "50 reçus numérotés, à votre en-tête.",
        en_tete="structure",
        feuillets=50,
    ),
    _deja(
        "carnet-bons-de-commande",
        "Carnet de bons de commande",
        "carnets-a-souches",
        "50 bons A5 numérotés, à votre en-tête.",
        en_tete="structure",
        feuillets=50,
    ),
    _deja(
        "registre-de-caisse",
        "Registre de caisse",
        "registres",
        "Recettes, dépenses et solde du jour, à votre en-tête.",
        en_tete="structure",
    ),
    _deja(
        "ordonnancier-a5",
        "Ordonnancier A5 à votre en-tête",
        "ordonnanciers",
        "Carnet de 50 ordonnances numérotées, à l'en-tête du prescripteur.",
        en_tete="prescripteur",
        feuillets=50,
    ),
    _deja(
        "registre-de-consultations",
        "Registre de consultations",
        "registres",
        "Registre à l'en-tête de la structure.",
        en_tete="structure",
        a_verifier=SOIGNANT,
    ),
    _p(
        "registre",
        "Registre des recettes journalières",
        "registres",
        "Les recettes de chaque jour, à votre en-tête.",
        None,
        "recettes",
    ),
    _p(
        "registre",
        "Registre du courrier",
        "registres",
        "Courrier reçu et envoyé, à votre en-tête.",
        None,
        "courrier",
    ),
    _p(
        "registre",
        "Registre des rendez-vous",
        "registres",
        "Les rendez-vous du service, à votre en-tête.",
        None,
        "rendezvous",
    ),
    _p("enveloppe", "Enveloppes à votre en-tête", BUREAU, "Lot de 100 enveloppes, 220 × 110 mm."),
    _p("correspondance", "Cartes de correspondance", BUREAU, "Lot de 100 cartes, 210 × 100 mm."),
    _p(
        "blocnotes",
        "Bloc-notes à votre logo",
        BUREAU,
        "Bloc de 50 feuilles A5 : ligné, quadrillé, à points ou à cocher.",
    ),
    _p(
        "affiche",
        "Affiche d'accueil",
        BUREAU,
        "Heures d'ouverture, tarifs, consignes ou rendez-vous par QR code, en A4.",
    ),
    _p(
        "affiche",
        "Affiche du lavage des mains",
        BUREAU,
        "Les gestes du lavage des mains, à votre logo, en A4.",
        SOIGNANT,
        "mains",
    ),
    _p("ticket", "Tickets d'attente", BUREAU, "Carnet de 100 tickets numérotés."),
    _p(
        "pochette",
        "Pochettes à votre logo",
        BUREAU,
        "Lot de 100 pochettes : radiographies, résultats ou sachet de pharmacie.",
    ),
    _p(
        "livre",
        "Livre, mémoire ou rapport",
        BUREAU,
        "Couverture d'un livre, page de garde d'un mémoire ou d'un rapport de stage.",
    ),
    _p(
        "etiquette",
        "Autocollants et étiquettes",
        BUREAU,
        "Rouleau de 500 : autocollant de votre marque, étiquette de dossier.",
    ),
    _p(
        "etiquette",
        "Étiquettes de pharmacie et de laboratoire",
        BUREAU,
        "Rouleau de 500 : posologie, prélèvement ou flacon.",
        SOIGNANT,
        "posologie",
        "prelevement",
        "flacon",
    ),
    _p(
        "calendrier",
        "Calendrier à votre logo",
        BUREAU,
        "Lot de 50 : mural, de bureau ou de poche.",
        DATES,
    ),
    _p(
        "agenda", "Agenda à votre logo", BUREAU, "Agenda A5 : semaine, rendez-vous ou garde.", DATES
    ),
    _p(
        "facture",
        "Factures à votre en-tête",
        "carnets-a-souches",
        "Carnet de 50 factures numérotées.",
        FISCAL,
    ),
    # Cartes, badges, cachets
    _p("rendezvous", "Cartes de rendez-vous", CARTES, "Boîte de 100 cartes, recto verso."),
    _p(
        "cadeau",
        "Cartes cadeau",
        CARTES,
        "Boîte de 100 cartes : montant, soin offert, naissance ou merci.",
    ),
    _p(
        "fidelite",
        "Cartes de fidélité",
        CARTES,
        "Boîte de 100 cartes à tampons, forfait ou parrainage.",
    ),
    _p(
        "membre",
        "Cartes de membre",
        CARTES,
        "Boîte de 100 cartes : membre, famille, privilège ou donneur de sang.",
    ),
    _p("badge", "Badge à votre nom", CARTES, "Badge du personnel, du stagiaire ou du visiteur."),
    _p(
        "cachet",
        "Cachet à votre nom",
        CARTES,
        "Rond, ovale, carré ou dateur. Nous vérifions votre qualité avant de le faire.",
    ),
    _p("bracelet", "Bracelets de patient", CARTES, "Boîte de 100 bracelets à écrire, 250 × 25 mm."),
    _p(
        "cartesante",
        "Cartes de santé",
        CARTES,
        "Boîte de 100 : patient, groupe sanguin, urgence ou adhérent.",
        SOIGNANT,
    ),
    # Contenu médical : caché jusqu'à la relecture d'un soignant
    _p(
        "ordonnance",
        "Ordonnanciers spécialisés",
        "ordonnanciers",
        "Pédiatrie, dentaire, kinésithérapie, soins infirmiers et autres.",
        SOIGNANT,
    ),
    _p(
        "registre",
        "Registres de soins",
        "registres",
        "Urgences, maternité, vaccination, laboratoire, pharmacie et autres.",
        SOIGNANT,
    ),
    _p("examens", "Demandes d'examens", SOINS, "Carnet de 50 demandes d'examens A5.", SOIGNANT),
    _p("certificat", "Certificats médicaux", SOINS, "Carnet de 50 certificats A5.", SOIGNANT),
    _p(
        "resultats",
        "Résultats d'analyses",
        SOINS,
        "Carnet de 50 feuilles de résultats A5.",
        SOIGNANT,
    ),
    _p("reference", "Fiches de référence", SOINS, "Carnet de 50 fiches de référence A5.", SOIGNANT),
    _p("dossier", "Fiches patient", SOINS, "Lot de 100 fiches A4.", SOIGNANT),
    _p(
        "fiche",
        "Fiches de service",
        SOINS,
        "Lot de 100 fiches A4 : surveillance, sortie, stock et autres.",
        SOIGNANT,
    ),
    _p(
        "suivi",
        "Carnets de suivi",
        SOINS,
        "Lot de 100 : tension, diabète, grossesse, croissance.",
        SOIGNANT,
    ),
    _p(
        "vaccination", "Cartes de vaccination", SOINS, "Lot de 100 cartes de vaccination.", SOIGNANT
    ),
    _p("soins", "Feuilles de soins", SOINS, "Lot de 100 feuilles A4 pour le service.", SOIGNANT),
    _p(
        "garde",
        "Blocs de garde et de relève",
        SOINS,
        "Bloc de 50 feuilles A4 pour préparer la relève.",
        SOIGNANT,
    ),
    _p(
        "etudiant",
        "Fiches d'étudiant",
        SOINS,
        "Bloc de 50 feuilles A4 pour les cours et le stage.",
        SOIGNANT,
    ),
    _p("stage", "Cahier de stage", SOINS, "Cahier A5 à votre nom.", SOIGNANT),
    _p(
        "brochure",
        "Brochures de sensibilisation",
        SOINS,
        "Lot de 100 brochures, à votre logo.",
        SOIGNANT,
    ),
    # Objets et tenues de l'outil en 3D
    _objet("tasse", "Tasse à votre nom", "Votre nom, votre fonction et votre logo sur une tasse."),
    _objet("gourde", "Gourde à votre nom", "Imprimée ou gravée, à votre nom ou à votre logo."),
    _objet("sac", "Sac en toile à votre nom", "Sac en toile imprimé ou brodé."),
    _objet(
        "carnet",
        "Carnet et stylo à votre nom",
        "Un carnet à élastique et son stylo, à votre image.",
    ),
    _objet("pot", "Pot à crayons à votre nom", "Pour le bureau ou le poste de soins."),
    _objet(
        "plaque", "Plaque de bureau à votre nom", "Votre nom et votre fonction, sur votre bureau."
    ),
    _objet(
        "tshirt", "T-shirt à votre image", "Imprimé ou brodé, pour vous ou pour toute l'équipe."
    ),
    _objet(
        "tunique",
        "Tunique à votre nom",
        "Tunique de soignant brodée à votre nom.",
        "tuniques",
        "broderie",
    ),
    Fiche(
        "blouse-a-votre-nom",
        "Blouse à votre nom",
        "blouses-medicales",
        "Choisissez un modèle, voyez-le porté, avec votre nom et votre logo.",
        ("mockups:photo", "mockups:blouse"),
        poste="broderie",
    ),
]


def image(fiche: Fiche) -> str:
    """Aperçu livré avec le site (web/boutique/public/articles/)."""
    return f"/articles/{fiche.slug}.webp"


async def a_preparer(session: AsyncSession) -> list[Fiche]:
    """Les fiches qui manquent : ni leur adresse ni leurs modèles ne sont déjà au catalogue."""
    slugs: set[str] = set()
    modeles: set[str] = set()
    for slug, lies in await session.execute(select(Produit.slug, Produit.modeles_outil)):
        slugs.add(slug)
        modeles.update(lies)
    return [f for f in FICHES if f.slug not in slugs and not modeles & set(f.modeles)]


async def preparer(session: AsyncSession) -> int:
    """Ajoute les fiches qui manquent, cachées ; renvoie leur nombre."""
    manquantes = await a_preparer(session)
    rayons = {r.slug: r for r in await session.scalars(select(Rayon))}
    modeles_de_rayons = {str(r["slug"]): r for r in [*RAYONS_DEMO, *RAYONS]}
    for fiche in manquantes:
        if fiche.rayon not in rayons:
            rayons[fiche.rayon] = Rayon(**modeles_de_rayons[fiche.rayon])
            session.add(rayons[fiche.rayon])
    await session.flush()
    for fiche in manquantes:
        objet = fiche.modeles[0].startswith("mockups")
        produit = Produit(
            slug=fiche.slug,
            nom=fiche.nom,
            resume=fiche.resume,
            rayon_id=rayons[fiche.rayon].id,
            personnalisable=objet,
            prix_public=None,
            prix_sur_demande=True,
            delai_jours=DELAI,
            poste_atelier=fiche.poste,
            en_tete=fiche.en_tete,
            feuillets_numerotes=fiche.feuillets,
            modeles_outil=list(fiche.modeles),
            est_actif=False,
            a_publier=True,
            a_verifier=fiche.a_verifier,
        )
        produit.images = [ImageProduit(url=image(fiche), texte_alternatif=f"Exemple : {fiche.nom}")]
        session.add(produit)
    await session.flush()
    return len(manquantes)
