"""Les exemples de la simulation (socle.simulation) : une classe, un pack, des séries de chaque
genre, une école abonnée, un groupe de staffs. Tout est inventé ; les questions portent sur
l'hygiène des mains et n'apprennent rien de plus."""

from datetime import UTC, date, datetime, timedelta
from typing import Any

from formation.models import (
    Abonnement,
    Base,
    DeclarationPaiement,
    Expose,
    Fiche,
    GenrePromotion,
    Inscription,
    Orateur,
    Promotion,
    Proposition,
    Question,
    Reglages,
    Reponse,
    Responsable,
    Serie,
    Staff,
    StatutFiche,
    StatutInscription,
    StatutSerie,
    StatutStaff,
    Tentative,
    TypeSerie,
)
from formation.schemas import NOTICE_VERSION
from socle.personnages import identifiant, personnage
from socle.simulation import Exemples, Graine

CODE_CLASSE = "DEMO26"
QUESTIONS: list[dict[str, Any]] = [
    {
        "enonce": "Combien de temps dure un lavage de mains à l'eau et au savon ?",
        "choix": ["10 secondes", "De 40 à 60 secondes", "5 minutes"],
        "bonnes": [1],
        "explication": "De 40 à 60 secondes, séchage compris.",
    },
    {
        "enonce": "Quand se frictionner les mains autour d'un soin ?",
        "choix": ["Avant le soin", "Après le soin", "Seulement si elles sont sales"],
        "bonnes": [0, 1],
        "explication": "Avant et après chaque soin.",
    },
    {
        "enonce": "Que faire de ses bijoux avant de se laver les mains ?",
        "choix": ["Les garder", "Les retirer"],
        "bonnes": [1],
        "explication": "Bagues et bracelets se retirent.",
    },
    {
        "enonce": "Les gants remplacent-ils l'hygiène des mains ?",
        "choix": ["Oui", "Non"],
        "bonnes": [1],
        "explication": "Non : les mains se lavent avant de les mettre et après les avoir retirés.",
    },
]


async def remplir(graine: Graine) -> None:
    maintenant = datetime.now(UTC)
    aujourdhui = date.today()
    etudiant, nouveau = personnage("formation", "etudiant"), personnage("formation", "nouveau")
    ecole = personnage("formation", "ecole")
    assert etudiant is not None and nouveau is not None and ecole is not None

    def _id(*parties: str) -> Any:
        return identifiant("formation", *parties)

    abonnement = Abonnement(
        id=_id("abonnement"),
        ecole="École Exemple",
        places=50,
        prix_par_etudiant_fcfa=2000,
        fin=aujourdhui + timedelta(days=200),
        note="Montant inventé pour la simulation.",
    )
    classe = Promotion(
        id=_id("classe"),
        ecole="École Exemple",
        filiere="Soins infirmiers",
        annee=1,
        classe="A",
        code=CODE_CLASSE,
        abonnement_id=abonnement.id,
    )
    pack = Promotion(
        id=_id("pack"),
        genre=GenrePromotion.PACK,
        ecole="Yasal Santé",
        filiere="Toutes filières",
        annee=3,
        code="PACKDEMO",
        titre="Pack examen (exemple)",
        description="Un pack inventé, au prix inventé, pour essayer l'achat.",
        prix_fcfa=5000,
        duree_jours=90,
        comment_payer="Simulation : aucun argent n'est demandé. Mettez une référence au hasard.",
        jours_parrainage=7,
    )
    communaute = Promotion(
        id=_id("communaute"),
        genre=GenrePromotion.COMMUNAUTE,
        ecole="Toutes les écoles",
        filiere="Toutes filières",
        annee=1,
        code="STAFDEMO",
    )

    def inscription(
        cle: str, promotion: Promotion, compte: Any, nom: str, pseudonyme: str, **autres: Any
    ) -> Inscription:
        return Inscription(
            id=_id("inscription", cle),
            promotion_id=promotion.id,
            compte_id=compte,
            nom=nom,
            pseudonyme=pseudonyme,
            notice_version=NOTICE_VERSION,
            notice_acceptee_le=maintenant,
            **{"statut": StatutInscription.ACCEPTEE, **autres},
        )

    lui = inscription("lui", classe, etudiant.id, etudiant.nom, "Ibrahim")
    camarades = [
        inscription(f"camarade{n}", classe, _id("compte", str(n)), f"{nom} Exemple", nom)
        for n, nom in enumerate(("Assitan", "Modibo", "Nana", "Youssouf"))
    ]
    a_accepter = inscription(
        "attente", classe, _id("compte", "attente"), "Sekou Exemple", "Sekou",
        statut=StatutInscription.EN_ATTENTE,
    )  # fmt: skip
    a_payer = inscription(
        "payeuse", pack, _id("compte", "payeuse"), "Djeneba Exemple", "Djeneba",
        statut=StatutInscription.EN_ATTENTE, conditions_acceptees_le=maintenant,
    )  # fmt: skip
    au_staff = inscription(
        "staff", communaute, etudiant.id, etudiant.nom, "Ibrahim",
        ecole="École Exemple", filiere="Soins infirmiers",
    )  # fmt: skip

    fiche = Fiche(
        id=_id("fiche"),
        promotion_id=classe.id,
        titre="L'hygiène des mains (exemple)",
        contenu="Avant et après chaque soin.\n\nÀ l'eau et au savon : de 40 à 60 secondes.",
        statut=StatutFiche.PUBLIEE,
        relue_par="Dr Exemple",
        relue_le=maintenant,
    )

    def serie(cle: str, promotion: Promotion, type_: TypeSerie, titre: str, **autres: Any) -> Serie:
        valeurs = {
            "statut": StatutSerie.PUBLIEE,
            "ouvre_le": maintenant - timedelta(days=1),
            "relue_par": "Dr Exemple",
            "relue_le": maintenant - timedelta(days=2),
            **autres,
        }
        return Serie(
            id=_id("serie", cle),
            promotion_id=promotion.id,
            type=type_,
            titre=titre,
            questions=[
                Question(id=_id("question", cle, str(rang)), rang=rang, theme="Hygiène", **question)
                for rang, question in enumerate(QUESTIONS, 1)
            ],
            **valeurs,
        )

    fini = serie(
        "fini", classe, TypeSerie.QUIZ, "Quiz d'hier (exemple)", secondes_par_question=30,
        ouvre_le=maintenant - timedelta(days=2), ferme_le=maintenant - timedelta(hours=20),
    )  # fmt: skip
    series = [
        serie("exercice", classe, TypeSerie.EXERCICE, "Exercice : l'hygiène des mains"),
        serie(
            "quiz", classe, TypeSerie.QUIZ, "Quiz du jour (exemple)", secondes_par_question=30,
            ferme_le=maintenant + timedelta(days=2),
        ),
        serie("examen", classe, TypeSerie.EXAMEN, "Examen blanc (exemple)", duree_minutes=20),
        fini,
        serie(
            "a_relire", classe, TypeSerie.EXERCICE, "Une série à relire (exemple)",
            statut=StatutSerie.BROUILLON, relue_par="", relue_le=None,
        ),
        serie("extrait", pack, TypeSerie.EXERCICE, "Extrait du pack (exemple)", est_libre=True),
        serie("pack", pack, TypeSerie.EXAMEN, "Examen blanc du pack", duree_minutes=20),
    ]  # fmt: skip

    def passage(qui: Inscription, justes: int, secondes: int) -> Tentative:
        """Le quiz fermé, déjà passé : le classement et la correction ont de quoi montrer."""
        debut = maintenant - timedelta(days=1)
        return Tentative(
            serie_id=fini.id,
            inscription_id=qui.id,
            ordre=[str(q.id) for q in fini.questions],
            commencee_le=debut,
            terminee_le=debut + timedelta(seconds=secondes),
            deja_terminee=True,
            score=justes,
            meilleur_score=justes,
            duree_ms=secondes * 1000,
            reponses=[
                Reponse(
                    question_id=q.id,
                    servie_le=debut + timedelta(seconds=10 * n),
                    repondue_le=debut + timedelta(seconds=10 * n + 8),
                    choix=q.bonnes if n < justes else [0 if q.bonnes != [0] else 1],
                    correcte=n < justes,
                )
                for n, q in enumerate(fini.questions)
            ],
        )

    async with graine.session() as session:
        session.add(
            Reglages(
                id=1,
                responsable="Simulation",
                contact="Simulation",
                conservation="Les exemples sont effacés chaque jour.",
                conditions_vente="Simulation : rien n'est vendu.",
                emetteur="Simulation",
                rappels_passes_le=maintenant,
            )
        )
        session.add(abonnement)
        await session.flush()
        session.add_all([classe, pack, communaute])
        await session.flush()
        session.add_all([lui, *camarades, a_accepter, a_payer, au_staff, fiche])
        session.add(Responsable(abonnement_id=abonnement.id, compte_id=ecole.id, nom=ecole.nom))
        session.add_all(series)
        await session.flush()
        session.add_all(
            [
                passage(lui, 3, 62),
                passage(camarades[0], 4, 55),
                passage(camarades[1], 2, 70),
                passage(camarades[2], 3, 81),
                DeclarationPaiement(
                    inscription_id=a_payer.id,
                    moyen="orange_money",
                    reference="EXEMPLE-0001",
                    declaree_le=maintenant,
                ),
                Proposition(
                    inscription_id=camarades[0].id,
                    enonce="Faut-il se sécher les mains après le lavage ?",
                    choix=["Oui", "Non"],
                    bonnes=[0],
                    explication="Une question proposée par une étudiante inventée.",
                ),
                Expose(
                    id=_id("expose"),
                    promotion_id=classe.id,
                    titre="Présenter l'hygiène des mains (exemple)",
                    lieu="Salle Exemple",
                    prevu_le=maintenant + timedelta(days=3),
                    orateurs=[Orateur(inscription_id=lui.id)],
                ),
                Staff(
                    promotion_id=communaute.id,
                    auteur_id=au_staff.id,
                    sujet="L'hygiène des mains (exemple)",
                    plan=["Pourquoi", "Quand", "Comment"],
                    disponibilites="Mardi soir",
                    statut=StatutStaff.PROPOSE,
                ),
            ]
        )


EXEMPLES = Exemples(outil="formation", metadata=Base.metadata, remplir=remplir)
