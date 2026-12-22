"""Le bot conduit les staffs dans les groupes Telegram.

La veille : annonce dans le groupe et à l'entrée de la communauté ; l'exposant confirme d'un
bouton ; sans réponse trois heures avant, l'équipe est prévenue. Puis la séance, en 35 minutes au
plus : annonce et « Je suis là » (15 minutes avant), exposé (seul l'exposant écrit), questions,
exercice (un bouton par réponse, le groupe est fermé), correction animée par l'exposant, bilan.

Chaque passage fait avancer d'un pas ce qui est dû. L'étape n'est notée qu'une fois son message
parti : si Telegram ou Comptes ne répond pas, le même pas est refait au passage suivant. Une séance
en retard de plus de dix minutes est arrêtée et l'équipe prévenue.

Rien de ce qui s'écrit dans le groupe n'est lu ni gardé : seulement les présences et les réponses
données avec les boutons.
"""

import logging
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

import httpx
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from formation import passage, staffs
from formation.config import ParametresFormation
from formation.messager import Message, Refus, dans_le_groupe, prevenir, remettre
from formation.models import (
    Etape,
    GenreStaff,
    Groupe,
    Inscription,
    Presence,
    Question,
    RappelEnvoye,
    ReponseStaff,
    Serie,
    Staff,
    StatutQuestions,
    StatutSerie,
    StatutStaff,
    TypeSerie,
)

journal = logging.getLogger("formation.conduite")

VEILLE = timedelta(days=1)
SANS_REPONSE = timedelta(hours=3)
LAISSER_REPONDRE = timedelta(minutes=30)  # date fixée le jour même : pas d'alerte aussitôt
ANNONCE = timedelta(minutes=15)
EXPOSE = timedelta(minutes=5)
INTERVENTION = timedelta(minutes=1)  # exercice proposé : l'étudiant dit pourquoi
QUESTIONS = timedelta(minutes=5)
EXERCICE = timedelta(minutes=15)
PAR_QUESTION = timedelta(minutes=3)
CORRECTION = timedelta(minutes=10)
ENTRE_CORRECTIONS = timedelta(seconds=4)  # Telegram : 20 messages par minute dans un groupe
RALLONGE = timedelta(minutes=2)
RETARD_MAX = timedelta(minutes=10)
LETTRES = "ABCDE"


def par_question(staff: Staff) -> timedelta:
    return min(PAR_QUESTION, EXERCICE / max(len(staff.questions), 1))


def _minutes(duree: timedelta) -> str:
    return f"{int(duree.total_seconds() // 60)} min"


def _quand(instant: datetime) -> str:
    return f"{instant:%d/%m à %H:%M}"  # Bamako est à l'heure UTC


def _pluriel(nombre: int, mot: str) -> str:
    return f"{nombre} {mot}{'s' if nombre > 1 else ''}"


def _titre(staff: Staff) -> str:
    if staff.genre == GenreStaff.EXERCICE:
        return f"{staff.sujet}\nExercice proposé par {staffs.presente_par(staff)}"
    return f"{staff.sujet}\nPrésenté par {staffs.presente_par(staff)}"


def _deroulement(staff: Staff) -> str:
    etapes = []
    if staff.genre == GenreStaff.EXPOSE:
        etapes += [f"exposé ({_minutes(EXPOSE)})", f"questions ({_minutes(QUESTIONS)})"]
    if staffs.a_un_exercice(staff):
        duree = _minutes(par_question(staff) * len(staff.questions))
        etapes += [f"exercice ({duree})", f"correction ({_minutes(CORRECTION)})"]
    return "Au programme : " + ", ".join(etapes) + "."


async def _une_fois(session: AsyncSession, cle: str) -> bool:
    """Vrai si ce message n'est pas encore parti ; il est noté avec la suite de la transaction."""
    nouvelle = await session.scalar(
        insert(RappelEnvoye)
        .values(cle=cle, envoye_le=passage.maintenant())
        .on_conflict_do_nothing()
        .returning(RappelEnvoye.cle)
    )
    return nouvelle is not None


async def _alerter(
    session: AsyncSession, parametres: ParametresFormation, staff: Staff, texte: str
) -> None:
    comptes = await staffs.responsables(session, staff)
    adresse = f"{parametres.url_publique}/equipe/promotions/{staff.promotion_id}/staffs"
    messages = [Message(c, f"{texte}\n{adresse}") for c in comptes]
    await prevenir(parametres, messages)


# --- Avant la séance --------------------------------------------------------------------------


async def _preparer(
    session: AsyncSession, parametres: ParametresFormation, staff: Staff, instant: datetime
) -> None:
    """Les messages de la veille et du jour, chacun une fois par date fixée."""
    assert staff.prevu_le is not None
    marque = f"{staff.id}:{staff.prevu_le:%Y%m%d%H%M}"
    if instant >= staff.prevu_le:
        # À l'heure dite sans confirmation : la séance n'a pas commencé.
        if not staffs.est_confirme(staff) and await _une_fois(session, f"staff-absent:{marque}"):
            await _alerter(
                session, parametres, staff,
                f"Le staff « {staff.sujet} » n'a pas commencé : personne n'a confirmé. "
                "Donnez-lui une autre date ou annulez-le.",
            )  # fmt: skip
            await session.commit()
        return
    if await _une_fois(session, f"staff-confirmer:{marque}"):
        texte = (
            f"Votre staff est le {_quand(staff.prevu_le)} : {staff.sujet}.\n\n"
            "Serez-vous là ? Sans votre réponse, la séance ne commencera pas."
        )
        bouton = {"texte": "Je serai là", "donnee": f"c:{staff.id.hex}"}
        await remettre(
            parametres,
            [
                Message(e.inscription.compte_id, texte, bouton)
                for e in staff.exposants
                if e.confirme_le is None
            ],
        )
        if staff.statut_questions == StatutQuestions.A_RELIRE:
            adresse = f"{parametres.url_publique}/equipe/promotions/{staff.promotion_id}/staffs"
            texte = (
                f"L'exercice du staff « {staff.sujet} » attend votre relecture. Sans elle, la "
                f"séance du {_quand(staff.prevu_le)} se fera sans exercice.\n{adresse}"
            )
            await prevenir(
                parametres, [Message(c, texte) for c in await staffs.relecteurs(session)]
            )
        await session.commit()
    groupe = await staffs.groupe_de(session, staff.promotion_id)
    pour_tous = [groupe] if groupe else []
    if staff.promotion.genre == "communaute":
        pour_tous += await staffs.entrees(session)
    if staff.prevu_le - instant <= ANNONCE:
        pour_tous = []  # fixé au dernier moment : l'annonce de la séance suffit
    for cible in pour_tous:
        if not await _une_fois(session, f"staff-veille:{cible.id.hex}:{marque}"):
            continue
        texte = f"Staff le {_quand(staff.prevu_le)}\n\n{_titre(staff)}"
        if staff.motivation:
            texte += f"\n\n{staff.motivation}"
        boutons = []
        if cible.promotion_id is None:
            texte += f"\n\n{staff.promotion.titre}. Pour y assister, inscrivez-vous."
            boutons = [[{"texte": "Rejoindre les staffs", "commencer": "staffs"}]]
        try:
            await dans_le_groupe(parametres, cible.id, "message", texte=texte, boutons=boutons)
        except Refus as exc:  # le bot n'est plus dans ce groupe : ne pas recommencer sans fin
            journal.warning("Annonce refusée par Telegram : %s", exc)
        await session.commit()
    demande_le = await session.scalar(
        select(RappelEnvoye.envoye_le).where(RappelEnvoye.cle == f"staff-confirmer:{marque}")
    )
    if (
        instant >= staff.prevu_le - SANS_REPONSE
        and demande_le is not None
        and instant >= demande_le + LAISSER_REPONDRE
        and not staffs.est_confirme(staff)
        and await _une_fois(session, f"staff-silence:{marque}")
    ):
        await _alerter(
            session, parametres, staff,
            f"Pas de réponse de l'exposant pour le staff du {_quand(staff.prevu_le)} : "
            f"{staff.sujet}. Joignez-le, changez la date ou mettez un autre staff à sa place.",
        )  # fmt: skip
        await session.commit()


# --- La séance --------------------------------------------------------------------------------


class Seance:
    """Un pas d'une séance, dans son groupe."""

    def __init__(
        self,
        session: AsyncSession,
        parametres: ParametresFormation,
        staff: Staff,
        groupe: Groupe,
        instant: datetime,
    ) -> None:
        self.session, self.parametres, self.instant = session, parametres, instant
        self.staff, self.groupe = staff, groupe

    async def dire(
        self, texte: str, boutons: list[list[dict[str, str]]] | None = None, epingler: bool = False
    ) -> int | None:
        bilan = await dans_le_groupe(
            self.parametres, self.groupe.id, "message",
            texte=texte, boutons=boutons or [], epingler=epingler,
        )  # fmt: skip
        numero = bilan.get("message_id")
        return numero if isinstance(numero, int) else None

    async def essayer(self, action: str, **donnees: Any) -> bool:
        """Une action utile mais pas indispensable : un refus n'arrête pas la séance."""
        try:
            await dans_le_groupe(self.parametres, self.groupe.id, action, **donnees)
        except Refus as exc:
            journal.warning("Staff %s, %s refusé : %s", self.staff.id, action, exc)
            return False
        return True

    async def fermer(self) -> None:
        """Seuls les exposants écrivent. Si aucun ne peut recevoir la parole, le groupe reste
        ouvert : mieux vaut du bruit qu'un exposé impossible."""
        parlent = [
            await self.essayer("parole", compte_id=str(e.inscription.compte_id), ouverte=True)
            for e in self.staff.exposants
        ]
        if any(parlent):
            await self.essayer("ecriture", ouverte=False)

    def noter(self, etape: Etape, duree: timedelta, rang: int = 0) -> None:
        self.staff.etape, self.staff.rang = etape, rang
        self.staff.fin_etape_le = self.instant + duree

    async def avancer(self) -> None:
        etape = self.staff.etape
        questions = len(self.staff.questions)
        exercice = staffs.a_un_exercice(self.staff)
        if etape == Etape.ATTENTE:
            await self.annoncer()
        elif etape == Etape.ANNONCE:
            await self.ouvrir()
        elif etape == Etape.EXPOSE and self.staff.genre == GenreStaff.EXPOSE:
            await self.essayer("ecriture", ouverte=True)
            await self.dire(
                f"Merci ! Place à vos questions, pendant {_minutes(QUESTIONS)}. "
                "Écrivez-les ici ou envoyez un message vocal."
            )
            self.noter(Etape.QUESTIONS, QUESTIONS)
        elif etape in (Etape.EXPOSE, Etape.QUESTIONS) and exercice:
            await self.poser(1)
        elif etape == Etape.EXERCICE and self.staff.rang < questions:
            await self.poser(self.staff.rang + 1)
        elif etape == Etape.EXERCICE:
            await self.corriger(1)
        elif etape == Etape.CORRECTION and self.staff.rang < questions:
            await self.corriger(self.staff.rang + 1)
        else:
            await self.finir()

    async def annoncer(self) -> None:
        boutons = [[{"texte": "Je suis là", "donnee": f"p:{self.staff.id.hex}"}]]
        if self.staff.support:
            boutons.append([{"texte": "Ouvrir le support", "url": self.staff.support}])
        assert self.staff.prevu_le is not None
        texte = (
            f"Staff à {self.staff.prevu_le:%H:%M}\n\n{_titre(self.staff)}\n\n"
            f"{_deroulement(self.staff)}\n\nAppuyez sur « Je suis là » pour noter votre présence."
        )
        self.staff.annonce_id = await self.dire(texte, boutons, epingler=True)
        self.staff.etape, self.staff.fin_etape_le = Etape.ANNONCE, self.staff.prevu_le

    async def ouvrir(self) -> None:
        assert self.staff.prevu_le is not None
        if self.instant < self.staff.prevu_le:
            # Commencée en avance par l'équipe : l'exposé se note dès la fin, sans attendre l'heure.
            self.staff.prevu_le = self.instant
            if self.staff.expose:
                self.staff.expose.prevu_le = self.instant
        await self.fermer()
        if self.staff.genre == GenreStaff.EXPOSE:
            await self.dire(
                f"C'est parti : {_titre(self.staff)}\n\n"
                f"Vous avez {_minutes(EXPOSE)} : 1 minute pour vous présenter et donner vos "
                "objectifs, 3 minutes pour le sujet, 1 minute pour conclure et remercier.\n\n"
                "Les questions viennent juste après."
            )
            self.noter(Etape.EXPOSE, EXPOSE)
        else:
            texte = f"C'est parti : {_titre(self.staff)}"
            if self.staff.motivation:
                texte += f"\n\n« {self.staff.motivation} »"
            await self.dire(f"{texte}\n\nUne minute pour nous le présenter, puis on commence.")
            self.noter(Etape.EXPOSE, INTERVENTION)

    async def poser(self, rang: int) -> None:
        if rang == 1:
            await self.fermer()
        question = self.staff.questions[rang - 1]
        duree = par_question(self.staff)
        choix = "\n".join(
            f"{lettre}. {c}" for lettre, c in zip(LETTRES, question["choix"], strict=False)
        )
        boutons = [
            [
                {"texte": LETTRES[i], "donnee": f"r:{self.staff.id.hex}:{rang}:{i}"}
                for i in range(len(question["choix"]))
            ]
        ]
        consigne = (
            "\n\nRépondez avec les boutons : votre réponse reste privée et se change tant que le "
            "temps n'est pas fini."
            if rang == 1
            else ""
        )
        await self.dire(
            f"Question {rang} sur {len(self.staff.questions)} ({_minutes(duree)})\n\n"
            f"{question['enonce']}\n\n{choix}{consigne}",
            boutons,
        )
        self.noter(Etape.EXERCICE, duree, rang)

    async def corriger(self, rang: int) -> None:
        question = self.staff.questions[rang - 1]
        bonne = question["bonnes"][0]
        lignes = await self.session.execute(
            select(ReponseStaff.correcte, func.count())
            .where(ReponseStaff.staff_id == self.staff.id, ReponseStaff.rang == rang)
            .group_by(ReponseStaff.correcte)
        )
        nombres = {correcte: n for correcte, n in lignes.all()}
        total = sum(nombres.values())
        texte = (
            f"Correction, question {rang}\n\n{question['enonce']}\n\n"
            f"Réponse : {LETTRES[bonne]}. {question['choix'][bonne]}"
        )
        if question["explication"]:
            texte += f"\n{question['explication']}"
        if total:
            texte += f"\n\n{_pluriel(nombres.get(True, 0), 'réponse')} juste"
            texte += f"{'s' if nombres.get(True, 0) > 1 else ''} sur {total}."
        if rang < len(self.staff.questions):
            await self.dire(texte)
            self.noter(Etape.CORRECTION, ENTRE_CORRECTIONS, rang)
            return
        await self.essayer("ecriture", ouverte=True)
        await self.dire(
            f"{texte}\n\nLe groupe est ouvert pendant {_minutes(CORRECTION)}. "
            f"{staffs.presente_par(self.staff)} reprend les questions avec vous, point par point."
        )
        self.noter(Etape.CORRECTION, CORRECTION, rang)

    async def finir(self) -> None:
        await rendre_la_parole(self)
        copies = await _copies(self.session, self.staff.id)
        presents = await self.session.scalar(
            select(func.count()).select_from(Presence).where(Presence.staff_id == self.staff.id)
        )
        faite = self.staff.etape == Etape.CORRECTION
        texte = f"Le staff est terminé. Merci à {staffs.presente_par(self.staff)}, et à tous !"
        if presents:
            texte += f"\n\n{_pluriel(presents, 'présent')}."
        if faite and copies:
            meilleurs = sorted(copies, key=lambda c: (-c.bonnes, c.inscription.numero))[:3]
            texte += "\nLes meilleurs à l'exercice : " + ", ".join(
                f"{c.inscription.pseudonyme} ({c.bonnes} sur {len(self.staff.questions)})"
                for c in meilleurs
            )
            texte += "\n\nVotre résultat arrive en privé."
        if staffs.a_un_exercice(self.staff):
            texte += " L'exercice corrigé est dans votre espace, à refaire quand vous voulez."
            await _garder_l_exercice(self.session, self.staff, self.instant)
        await self.dire(texte)
        self.staff.statut, self.staff.etape = StatutStaff.TERMINE, Etape.FINIE
        self.staff.fin_etape_le = self.instant
        await self.session.commit()
        if faite:
            await prevenir(self.parametres, [_resultat(self.staff, c) for c in copies])
        suite = "Notez l'exposé." if self.staff.genre == GenreStaff.EXPOSE else ""
        await _alerter(
            self.session, self.parametres, self.staff,
            f"Staff terminé : {self.staff.sujet}. {_pluriel(presents or 0, 'présent')}. {suite}",
        )  # fmt: skip


async def rendre_la_parole(seance: Seance) -> None:
    await seance.essayer("ecriture", ouverte=True)
    for exposant in seance.staff.exposants:
        compte = str(exposant.inscription.compte_id)
        await seance.essayer("parole", compte_id=compte, ouverte=False)
    if seance.staff.annonce_id:
        await seance.essayer("detacher", message_id=seance.staff.annonce_id)


class Copie:
    def __init__(self, inscription: Inscription) -> None:
        self.inscription = inscription
        self.reponses: dict[int, ReponseStaff] = {}

    @property
    def bonnes(self) -> int:
        return sum(r.correcte for r in self.reponses.values())


async def _copies(session: AsyncSession, staff_id: UUID) -> list[Copie]:
    lignes = await session.execute(
        select(ReponseStaff, Inscription)
        .join(Inscription, Inscription.id == ReponseStaff.inscription_id)
        .where(ReponseStaff.staff_id == staff_id)
        .order_by(Inscription.numero, ReponseStaff.rang)
    )
    copies: dict[UUID, Copie] = {}
    for reponse, inscription in lignes.all():
        copie = copies.setdefault(inscription.id, Copie(inscription))
        copie.reponses[reponse.rang] = reponse
    return list(copies.values())


def _resultat(staff: Staff, copie: Copie) -> Message:
    """Le retour personnel : la note, puis ce qu'il faut revoir."""
    texte = (
        f"Staff « {staff.sujet} » : {_pluriel(copie.bonnes, 'bonne')} "
        f"réponse{'s' if copie.bonnes > 1 else ''} sur {len(staff.questions)}."
    )
    for rang, question in enumerate(staff.questions, 1):
        reponse = copie.reponses.get(rang)
        if reponse and reponse.correcte:
            continue
        bonne = question["choix"][question["bonnes"][0]]
        choisi = f"« {question['choix'][reponse.choix]} »" if reponse else "pas de réponse"
        texte += f"\n\nÀ revoir : {question['enonce']}\nVous : {choisi}. Il fallait : « {bonne} »."
        if question["explication"]:
            texte += f" {question['explication']}"
    if len(texte) > 3900:
        texte = texte[:3850].rsplit(" ", 1)[0] + "… La suite est dans votre espace."
    return Message(copie.inscription.compte_id, texte)


async def _garder_l_exercice(session: AsyncSession, staff: Staff, instant: datetime) -> None:
    """L'exercice, déjà relu, rejoint les séries de la promotion : on le refait, on le révise."""
    if staff.serie_id is not None:
        return
    serie = Serie(
        promotion_id=staff.promotion_id,
        type=TypeSerie.EXERCICE,
        titre=f"Staff : {staff.sujet}"[:160],
        statut=StatutSerie.PUBLIEE,
        ouvre_le=instant,
        relue_par=staff.relue_par,
        relue_le=staff.relue_le,
        questions=[Question(rang=rang, **q) for rang, q in enumerate(staff.questions, 1)],
    )
    session.add(serie)
    await session.flush()
    staff.serie_id = serie.id
    # Déjà annoncé dans le groupe : pas de second message « c'est ouvert ».
    await _une_fois(session, f"ouverture:{serie.id}")


# --- Un passage -------------------------------------------------------------------------------


def _echeance(staff: Staff) -> datetime:
    assert staff.prevu_le is not None
    if staff.etape == Etape.ATTENTE:
        return staff.prevu_le - ANNONCE
    return staff.fin_etape_le or staff.prevu_le


async def _conduire(
    session: AsyncSession, parametres: ParametresFormation, staff: Staff, instant: datetime
) -> bool:
    if staff.etape == Etape.ATTENTE:
        await _preparer(session, parametres, staff, instant)
        staff = await staffs.lire(session, staff.id, verrou=True)
        if staff.statut != StatutStaff.RETENU:
            return False
    if instant < _echeance(staff):
        return False
    if staff.etape in (Etape.ATTENTE, Etape.ANNONCE) and not staffs.est_confirme(staff):
        return False
    groupe = await staffs.groupe_de(session, staff.promotion_id)
    if groupe is None:
        return False
    seance = Seance(session, parametres, staff, groupe, instant)
    # Commencer en retard : jusqu'à dix minutes après l'heure prévue, pas au-delà.
    assert staff.prevu_le is not None
    limite = staff.prevu_le if staff.etape == Etape.ATTENTE else _echeance(staff)
    if instant > limite + RETARD_MAX and staff.etape != Etape.ARRET:
        await _interrompre(seance)
        return True
    await seance.avancer()
    await session.commit()
    return True


async def _interrompre(seance: Seance) -> None:
    """Le programme ou Telegram s'est arrêté trop longtemps : on rend la parole au groupe. Pas
    encore commencé, le staff attend une nouvelle date ; sinon il est clos."""
    staff = seance.staff
    commencee = staff.etape in staffs.EN_SEANCE
    if staff.etape != Etape.ATTENTE:
        try:
            await rendre_la_parole(seance)
        except httpx.HTTPError as exc:
            journal.warning("Parole non rendue : %s", type(exc).__name__)
    if commencee:
        staff.statut, staff.etape = StatutStaff.TERMINE, Etape.FINIE
        texte = f"La séance « {staff.sujet} » s'est interrompue. Prévenez le groupe."
    else:
        staff.etape = Etape.FINIE
        texte = f"Le staff « {staff.sujet} » n'a pas pu commencer. Donnez-lui une autre date."
    await seance.session.commit()
    await _alerter(seance.session, seance.parametres, staff, texte)


async def passer(
    sessions: async_sessionmaker[AsyncSession], parametres: ParametresFormation
) -> int:
    """Un passage sur tous les staffs proches ou en cours ; renvoie le nombre de pas faits."""
    instant = passage.maintenant()
    async with sessions() as session:
        proches = list(
            await session.scalars(
                select(Staff.id)
                .where(
                    Staff.statut == StatutStaff.RETENU,
                    Staff.etape != Etape.FINIE,
                    Staff.prevu_le <= instant + VEILLE,
                )
                .order_by(Staff.prevu_le)
            )
        )
    nombre = 0
    for identifiant in proches:
        async with sessions() as session:
            try:
                staff = await staffs.lire(session, identifiant, verrou=True)
                if staff.statut == StatutStaff.RETENU:
                    nombre += await _conduire(session, parametres, staff, instant)
            except (httpx.HTTPError, Refus) as exc:
                # Le même pas sera refait : rien n'a été noté.
                journal.warning("Staff %s en attente : %s", identifiant, exc or type(exc).__name__)
    return nombre
