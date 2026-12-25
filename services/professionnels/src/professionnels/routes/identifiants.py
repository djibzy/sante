"""« Ce numéro est-il valable ? » : un employeur, sans compte, vérifie l'identifiant et le nom
qu'une personne lui a donnés. Et la carte professionnelle, dont le code mène à cette page."""

from typing import Any
from urllib.parse import urlencode

import segno
from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from professionnels import acces, identifiants
from professionnels.models import Profil
from professionnels.routes import parametres
from professionnels.schemas import CarteVue, ResultatVerification, SaisieVerification
from socle.db import session_db
from socle.limites import LimiteDebit

routeur = APIRouter(prefix="/api/v1", tags=["identifiant"])
# Assez pour un recruteur, trop peu pour essayer des noms au hasard.
VERIFICATIONS = LimiteDebit("verification", 30, 3600)


@routeur.post(
    "/verification",
    summary="Un identifiant et un nom vont-ils ensemble ?",
    dependencies=[Depends(VERIFICATIONS)],
)
async def verifier(
    saisie: SaisieVerification, session: AsyncSession = Depends(session_db)
) -> ResultatVerification:
    lu = identifiants.lire(saisie.numero)
    if lu is None:
        return ResultatVerification(valable=False)
    annee, numero = lu
    profil = await session.scalar(select(Profil).where(Profil.numero == numero))
    if (
        profil is None
        or profil.identifiant != f"YP-{annee}-{numero:04d}"  # None s'il n'est plus vérifié
        or not identifiants.meme_nom(saisie.nom, profil.nom)
    ):
        return ResultatVerification(valable=False)
    return ResultatVerification(valable=True, metier=profil.metier)


@routeur.get("/moi/carte", summary="Ma carte professionnelle, avec son code à scanner")
async def carte(
    request: Request, profil: Profil = Depends(acces.professionnel_verifie)
) -> CarteVue:
    identifiant = profil.identifiant or ""
    # Après le « # » : le navigateur qui ouvre le lien n'envoie ni le nom ni le numéro au serveur
    # de la page, donc à aucun journal.
    ancre = urlencode({"numero": identifiant, "nom": profil.nom})
    lien = f"{parametres(request).url_publique}/verifier#{ancre}"
    options: dict[str, Any] = {"scale": 5, "border": 2, "dark": "#1d1a17", "light": "#ffffff"}
    return CarteVue(
        identifiant=identifiant,
        nom=profil.nom,
        metier=profil.metier,
        specialite=profil.specialite,
        lien=lien,
        qr=segno.make(lien, error="m").svg_data_uri(**options),
    )
