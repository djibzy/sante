"""Ce que le bot transmet des groupes Telegram, par le service Comptes (réseau interne, clé
partagée ; Caddy n'ouvre jamais `/interne/*`). La réponse est une phrase que le bot redit."""

import hmac
from datetime import timedelta
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from formation import acces, activite, passage, staffs
from formation.conduite import LETTRES
from formation.models import (
    CodeGroupe,
    Etape,
    Groupe,
    Inscription,
    JournalAudit,
    Presence,
    Promotion,
    ReponseStaff,
    Staff,
    StatutInscription,
    StatutStaff,
)
from formation.routes import parametres
from formation.schemas import EvenementTelegram, ReponseTelegram
from socle.audit import journaliser
from socle.db import session_db

routeur = APIRouter(prefix="/interne/v1", tags=["entre services"], include_in_schema=False)

REGLES = (
    "Bienvenue aux staffs !\n\n"
    "• Le jour du staff, appuyez sur « Je suis là ».\n"
    "• Pendant l'exposé, seul l'exposant écrit ; vos questions viennent juste après.\n"
    "• On se respecte, et on reste sur le sujet.\n"
    "• Jamais le nom, la photo ou l'histoire d'un vrai patient.\n\n"
    "Pour présenter un sujet, ouvrez votre espace."
)


def service_reconnu(request: Request, x_cle_service: str = Header(default="")) -> None:
    attendue = parametres(request).cle_services.get_secret_value()
    if not attendue or not hmac.compare_digest(x_cle_service.encode(), attendue.encode()):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Service non reconnu")


@routeur.post(
    "/telegram/evenements",
    summary="Un groupe à relier, une demande d'entrée, un bouton appuyé",
    dependencies=[Depends(service_reconnu)],
)
async def evenement(
    recu: EvenementTelegram, request: Request, session: AsyncSession = Depends(session_db)
) -> ReponseTelegram:
    if recu.type == "relier" and recu.groupe_id:
        return await _relier(session, recu.groupe_id, recu)
    if recu.type == "entree" and recu.groupe_id:
        adresse = f"{parametres(request).url_publique}/staffs"
        return await _entrer(session, recu.groupe_id, recu.compte_id, adresse)
    if recu.type == "bouton" and recu.compte_id:
        return await _bouton(session, recu.compte_id, recu.donnee)
    return ReponseTelegram()


async def _relier(
    session: AsyncSession, groupe_id: UUID, recu: EvenementTelegram
) -> ReponseTelegram:
    code = await session.scalar(
        select(CodeGroupe).where(CodeGroupe.code == recu.code.upper()).with_for_update()
    )
    if code is None or code.expire_le <= passage.maintenant():
        return ReponseTelegram(
            texte="Ce code ne marche plus. Demandez-en un autre dans l'espace de l'équipe."
        )
    if code.promotion_id is not None:  # un groupe par promotion : le nouveau remplace l'ancien
        ancien = await staffs.groupe_de(session, code.promotion_id)
        if ancien is not None and ancien.id != groupe_id:
            await session.delete(ancien)
            await session.flush()
    groupe = await session.get(Groupe, groupe_id)
    if groupe is None:
        groupe = Groupe(id=groupe_id)
        session.add(groupe)
    groupe.promotion_id = code.promotion_id
    groupe.titre = recu.titre or "Groupe"
    groupe.relie_le = passage.maintenant()
    await session.delete(code)
    journaliser(
        session,
        JournalAudit,
        action="groupe.relie",
        objet_type="groupe",
        objet_id=groupe_id,
        details={"entree": code.promotion_id is None},
    )
    await session.commit()
    if groupe.promotion_id is None:
        texte = "C'est fait : j'annoncerai ici les staffs de la semaine."
    else:
        texte = REGLES
    return ReponseTelegram(accepter=True, texte=texte)


async def _entrer(
    session: AsyncSession, groupe_id: UUID, compte_id: UUID | None, adresse: str
) -> ReponseTelegram:
    groupe = await session.get(Groupe, groupe_id)
    if groupe is None or groupe.promotion_id is None:
        return ReponseTelegram(
            texte=f"Ce groupe n'est pas ouvert ici. Les staffs sont là : {adresse}"
        )
    inscription = None
    if compte_id is not None:
        inscription = await session.scalar(
            select(Inscription).where(
                Inscription.promotion_id == groupe.promotion_id,
                Inscription.compte_id == compte_id,
            )
        )
    if inscription is None:
        return ReponseTelegram(
            texte="Pour entrer dans ce groupe, inscrivez-vous d'abord : envoyez-moi /start staffs, "
            "créez votre compte et choisissez votre année. Une fois accepté, touchez de nouveau "
            "le lien du groupe."
        )
    if inscription.statut == StatutInscription.EN_ATTENTE:
        return ReponseTelegram(
            texte="Votre inscription attend encore l'accord de l'équipe. Vous recevrez un message "
            "ici, puis le lien du groupe marchera."
        )
    promotion = await acces.promotion(session, groupe.promotion_id)
    ouvert = await session.scalar(
        select(Inscription.id).where(
            Inscription.id == inscription.id, acces.est_ouvert(passage.maintenant())
        )
    )
    if ouvert is None:
        return ReponseTelegram(texte="Votre accès à ce groupe est fermé. Écrivez à l'équipe.")
    bienvenue = f"Bienvenue à {inscription.pseudonyme}"
    if inscription.filiere:
        bienvenue += f", {inscription.filiere}"
    if await _seance_en_cours(session, promotion):
        bienvenue = ""  # rien ne coupe un exposé
    else:
        bienvenue += " !"
    return ReponseTelegram(accepter=True, texte=REGLES, texte_groupe=bienvenue)


async def _seance_en_cours(session: AsyncSession, promotion: Promotion) -> bool:
    en_cours = await session.scalar(
        select(Staff.id)
        .where(
            Staff.promotion_id == promotion.id,
            Staff.statut == StatutStaff.RETENU,
            Staff.etape.in_(staffs.EN_SEANCE),
        )
        .limit(1)
    )
    return en_cours is not None


def _alerte(texte: str) -> ReponseTelegram:
    return ReponseTelegram(texte=texte, alerte=True)


async def _bouton(session: AsyncSession, compte_id: UUID, donnee: str) -> ReponseTelegram:
    genre, *reste = donnee.split(":")
    try:
        staff = await staffs.lire(session, UUID(hex=reste[0]))
        nombres = [int(x) for x in reste[1:]]
    except (ValueError, IndexError, HTTPException):
        return _alerte("Ce bouton ne sert plus.")
    moi = await session.scalar(
        select(Inscription).where(
            Inscription.promotion_id == staff.promotion_id,
            Inscription.compte_id == compte_id,
            acces.est_ouvert(passage.maintenant()),
        )
    )
    if moi is None:
        return _alerte("Inscrivez-vous d'abord aux staffs : envoyez-moi /start staffs en privé.")
    if genre == "c":
        return await _confirmer(session, staff, moi)
    if genre == "p":
        return await _present(session, staff, moi)
    if genre == "r" and len(nombres) == 2:
        return await _repondre(session, staff, moi, *nombres)
    return _alerte("Ce bouton ne sert plus.")


async def _confirmer(session: AsyncSession, staff: Staff, moi: Inscription) -> ReponseTelegram:
    exposant = next((e for e in staff.exposants if e.inscription_id == moi.id), None)
    if exposant is None or staff.statut != StatutStaff.RETENU or staff.prevu_le is None:
        return _alerte("Ce staff n'est plus au programme.")
    if staff.prevu_le + staffs.DUREE < passage.maintenant():
        return _alerte("La date de ce staff est passée. L'équipe va vous en proposer une autre.")
    exposant.confirme_le = exposant.confirme_le or passage.maintenant()
    await session.commit()
    return _alerte(f"C'est noté. À bientôt, le {staff.prevu_le:%d/%m à %H:%M} !")


async def _noter_presence(session: AsyncSession, staff: Staff, moi: Inscription) -> None:
    await session.execute(
        insert(Presence)
        .values(staff_id=staff.id, inscription_id=moi.id, arrivee_le=passage.maintenant())
        .on_conflict_do_nothing()
    )
    await activite.noter(session, moi, passage.maintenant())


async def _present(session: AsyncSession, staff: Staff, moi: Inscription) -> ReponseTelegram:
    if staff.statut != StatutStaff.RETENU or staff.etape == Etape.ATTENTE:
        return _alerte("Ce staff est terminé.")
    await _noter_presence(session, staff, moi)
    await session.commit()
    return ReponseTelegram(texte=f"Présence notée, {moi.pseudonyme}.")


async def _repondre(
    session: AsyncSession, staff: Staff, moi: Inscription, rang: int, choix: int
) -> ReponseTelegram:
    instant = passage.maintenant()
    en_cours = staff.etape == Etape.EXERCICE and staff.rang == rang
    # Un appui parti à temps sur un réseau lent compte encore.
    if (
        not en_cours
        or staff.fin_etape_le is None
        or instant > staff.fin_etape_le + timedelta(seconds=3)
    ):
        return _alerte("Le temps de cette question est fini.")
    question = staff.questions[rang - 1]
    if not 0 <= choix < len(question["choix"]):
        return _alerte("Ce bouton ne sert plus.")
    if any(e.inscription_id == moi.id for e in staff.exposants):
        return _alerte("C'est votre exercice : laissez les autres répondre.")
    await _noter_presence(session, staff, moi)
    valeurs = {
        "choix": choix,
        "correcte": choix in question["bonnes"],
        "repondue_le": instant,
    }
    await session.execute(
        insert(ReponseStaff)
        .values(staff_id=staff.id, inscription_id=moi.id, rang=rang, **valeurs)
        .on_conflict_do_update(index_elements=["staff_id", "inscription_id", "rang"], set_=valeurs)
    )
    await session.commit()
    return ReponseTelegram(texte=f"Réponse {LETTRES[choix]} enregistrée.")
