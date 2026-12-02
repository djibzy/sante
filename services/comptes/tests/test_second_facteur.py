"""Second code de connexion : l'application d'authentification du téléphone (TOTP)."""

import base64
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import select

from comptes import second_facteur as totp
from comptes.models import JetonRafraichissement, JournalAudit, Utilisateur
from comptes.outils import code_de_secours, retirer_second_facteur

from .conftest import MOT_DE_PASSE, URL, entete, inscrire
from .test_mot_de_passe import NOUVEAU, FauxSms, demander_code

AUTH = "/api/v1/auth"
SECOND = f"{AUTH}/second-facteur"
NUMERO = "76 12 34 56"


@pytest.fixture
def sms(app: FastAPI) -> FauxSms:
    faux = FauxSms()
    app.state.expediteur_sms = faux
    return faux


class Telephone:
    """Le téléphone de la personne : son application donne un code par demi-minute. Chaque
    lecture avance l'horloge du service d'un pas, comme si la personne attendait le code
    suivant : un code ne sert qu'une fois."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch, cle: str) -> None:
        self.secret = cle.replace(" ", "")
        self.instant = datetime.now(UTC)
        self.monkeypatch = monkeypatch

    def code(self) -> str:
        self.instant += timedelta(seconds=totp.PAS)
        instant = self.instant
        self.monkeypatch.setattr(totp, "maintenant", lambda: instant)
        return totp.code(self.secret, totp.pas_de(instant))

    def faux(self) -> str:
        """Un code qui n'est bon ni pour ce pas, ni pour ses voisins."""
        bons = {totp.code(self.secret, totp.pas_de(self.instant) + d) for d in (-1, 0, 1, 2)}
        return next(c for c in ("000000", "111111", "222222", "333333", "444444") if c not in bons)


def revendications(jetons: dict[str, Any]) -> dict[str, Any]:
    lues: dict[str, Any] = jwt.decode(jetons["jeton_acces"], options={"verify_signature": False})
    return lues


async def activer(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch, compte: dict[str, Any]
) -> tuple[Telephone, dict[str, Any]]:
    """Prépare puis active le second code ; renvoie le téléphone et la session qui en sort."""
    preparation = await client.post(
        f"{SECOND}/preparation", json={"mot_de_passe": MOT_DE_PASSE}, headers=entete(compte)
    )
    assert preparation.status_code == 200, preparation.text
    telephone = Telephone(monkeypatch, preparation.json()["cle"])
    activation = await client.post(
        f"{SECOND}/activation", json={"code": telephone.code()}, headers=entete(compte)
    )
    assert activation.status_code == 200, activation.text
    return telephone, activation.json()


async def connecter(client: AsyncClient, mot_de_passe: str = MOT_DE_PASSE, **autres: Any) -> Any:
    return await client.post(
        f"{AUTH}/connexion", json={"telephone": NUMERO, "mot_de_passe": mot_de_passe, **autres}
    )


def test_les_codes_suivent_la_norme(monkeypatch: pytest.MonkeyPatch) -> None:
    # Vecteurs d'essai de la RFC 6238 (SHA-1), tronqués à 6 chiffres.
    secret = base64.b32encode(b"12345678901234567890").decode()
    for secondes, attendu in (
        (59, "287082"),
        (1111111109, "081804"),
        (1111111111, "050471"),
        (1234567890, "005924"),
        (2000000000, "279037"),
        (20000000000, "353130"),
    ):
        assert totp.code(secret, secondes // totp.PAS) == attendu

    instant = datetime(2026, 12, 2, 9, 0, 10, tzinfo=UTC)
    monkeypatch.setattr(totp, "maintenant", lambda: instant)
    pas = totp.pas_de(instant)
    # Le pas courant, le précédent et le suivant sont admis ; pas au-delà.
    for decalage in (-1, 0, 1):
        assert totp.verifier(secret, totp.code(secret, pas + decalage), dernier_pas=None) == (
            pas + decalage
        )
    for decalage in (-2, 2):
        assert totp.verifier(secret, totp.code(secret, pas + decalage), dernier_pas=None) is None
    # Un code qui a servi, ou plus ancien que le dernier accepté, est refusé.
    assert totp.verifier(secret, totp.code(secret, pas), dernier_pas=pas) is None
    assert totp.verifier(secret, totp.code(secret, pas - 1), dernier_pas=pas) is None
    assert totp.verifier(secret, totp.code(secret, pas + 1), dernier_pas=pas) == pas + 1
    # Saisie avec une espace, comme l'application l'affiche ; saisies impossibles.
    bon = totp.code(secret, pas)
    assert totp.verifier(secret, f"{bon[:3]} {bon[3:]}", dernier_pas=None) == pas
    for saisie in ("", "12345", "1234567", "abcdef", "12 34"):
        assert totp.verifier(secret, saisie, dernier_pas=None) is None
    assert totp.verifier(None, bon, dernier_pas=None) is None
    assert totp.verifier("pas-de-la-base-32", bon, dernier_pas=None) is None

    # La clé tirée : 160 bits, que les applications lisent.
    tire = totp.nouveau_secret()
    assert len(base64.b32decode(tire)) == 20 and tire != totp.nouveau_secret()
    assert totp.cle_lisible("ABCDEFGHIJKL") == "ABCD EFGH IJKL"
    adresse = totp.lien(secret, "+223 76 12 34 56", "Yasal Santé")
    assert adresse.startswith("otpauth://totp/Yasal%20Sant%C3%A9%3A%2B223%2076%2012%2034%2056?")
    assert f"secret={secret}" in adresse and "issuer=Yasal%20Sant%C3%A9" in adresse
    assert "digits=6" in adresse and "period=30" in adresse
    assert totp.qr(adresse).startswith("data:image/svg+xml")


async def test_activer_le_second_code(
    app: FastAPI, client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    compte = await inscrire(client)
    assert compte["utilisateur"]["second_facteur_actif"] is False
    assert revendications(compte)["amr"] == ["pwd"]
    etat = await client.get(SECOND, headers=entete(compte))
    assert etat.json() == {"actif": False, "actif_le": None}
    assert (await client.get(SECOND)).status_code == 401

    # La clé ne se donne qu'à qui connaît le mot de passe.
    refus = await client.post(
        f"{SECOND}/preparation", json={"mot_de_passe": "pas-le-bon"}, headers=entete(compte)
    )
    assert refus.status_code == 400
    sans_cle = await client.post(
        f"{SECOND}/activation", json={"code": "123456"}, headers=entete(compte)
    )
    assert sans_cle.status_code == 409

    preparation = await client.post(
        f"{SECOND}/preparation", json={"mot_de_passe": MOT_DE_PASSE}, headers=entete(compte)
    )
    assert preparation.status_code == 200, preparation.text
    cle = preparation.json()
    assert len(cle["cle"].split()) == 8 and all(len(g) == 4 for g in cle["cle"].split())
    assert cle["lien"].startswith("otpauth://totp/Yasal%20Sant%C3%A9")
    assert cle["cle"].replace(" ", "") in cle["lien"]
    assert cle["qr"].startswith("data:image/svg+xml")
    # Tant que le premier code n'est pas vérifié, la connexion ne change pas.
    assert (await connecter(client)).status_code == 200

    telephone = Telephone(monkeypatch, cle["cle"])
    faux = await client.post(
        f"{SECOND}/activation", json={"code": telephone.faux()}, headers=entete(compte)
    )
    assert faux.status_code == 400 and "déjà servi" in faux.json()["detail"]
    activation = await client.post(
        f"{SECOND}/activation", json={"code": telephone.code()}, headers=entete(compte)
    )
    assert activation.status_code == 200, activation.text
    session = activation.json()
    assert session["utilisateur"]["second_facteur_actif"] is True
    assert revendications(session)["amr"] == ["pwd", "otp"]
    # Les sessions ouvertes sans second code sont fermées.
    vieille = await client.post(
        f"{AUTH}/rafraichir", json={"jeton_rafraichissement": compte["jeton_rafraichissement"]}
    )
    assert vieille.status_code == 401

    etat = (await client.get(SECOND, headers=entete(session))).json()
    assert etat["actif"] is True and etat["actif_le"]
    # Déjà actif : ni nouvelle clé, ni seconde activation.
    for chemin, corps in (
        ("preparation", {"mot_de_passe": MOT_DE_PASSE}),
        ("activation", {"code": telephone.code()}),
    ):
        deja = await client.post(f"{SECOND}/{chemin}", json=corps, headers=entete(session))
        assert deja.status_code == 409, deja.text

    # Mes données disent que le second code est actif, sans jamais donner la clé.
    donnees = await client.get(f"{AUTH}/mes-donnees", headers=entete(session))
    assert donnees.json()["compte"]["second_facteur_actif_le"]
    assert telephone.secret not in donnees.text
    async with app.state.sessions() as base:
        journal = (await base.execute(select(JournalAudit.action, JournalAudit.details))).all()
    assert {"second_facteur.prepare", "second_facteur.active"} <= {action for action, _ in journal}
    assert telephone.secret not in str(journal)


async def test_la_connexion_demande_le_second_code(
    app: FastAPI, client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    telephone, _ = await activer(client, monkeypatch, await inscrire(client))

    # Mot de passe faux : la réponse habituelle, rien sur le second code.
    assert (await connecter(client, "pas-le-bon")).json() == {
        "detail": "Numéro ou mot de passe incorrect"
    }
    # Mot de passe bon, code absent : l'interface apprend qu'il faut le demander.
    sans_code = await connecter(client)
    assert sans_code.status_code == 401
    assert sans_code.json()["detail"]["code"] == "second_facteur_requis"
    assert "application d'authentification" in sans_code.json()["detail"]["message"]
    assert "sante_rafraichissement" not in sans_code.cookies

    faux = await connecter(client, second_facteur=telephone.faux())
    assert faux.status_code == 401 and faux.json()["detail"]["code"] == "second_facteur_invalide"

    code = telephone.code()
    reussie = await connecter(client, second_facteur=f"{code[:3]} {code[3:]}")
    assert reussie.status_code == 200, reussie.text
    session = reussie.json()
    assert revendications(session)["amr"] == ["pwd", "otp"]
    # Le même code ne sert pas deux fois, même dans la demi-minute.
    rejoue = await connecter(client, second_facteur=code)
    assert rejoue.status_code == 401
    assert rejoue.json()["detail"]["code"] == "second_facteur_invalide"

    # La session garde son second facteur d'un rafraîchissement à l'autre.
    suite = await client.post(
        f"{AUTH}/rafraichir", json={"jeton_rafraichissement": session["jeton_rafraichissement"]}
    )
    assert suite.status_code == 200 and revendications(suite.json())["amr"] == ["pwd", "otp"]
    # Et après un changement de mot de passe.
    change = await client.post(
        f"{AUTH}/mot-de-passe",
        json={"actuel": MOT_DE_PASSE, "nouveau": NOUVEAU},
        headers=entete(suite.json()),
    )
    assert change.status_code == 200 and revendications(change.json())["amr"] == ["pwd", "otp"]

    async with app.state.sessions() as base:
        etapes = [
            details.get("etape")
            for (details,) in await base.execute(
                select(JournalAudit.details).where(JournalAudit.action == "connexion.echec")
            )
        ]
    assert etapes == ["mot_de_passe", "second_facteur", "second_facteur"]


async def test_cinq_codes_faux_verrouillent_le_compte(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    telephone, _ = await activer(client, monkeypatch, await inscrire(client))
    for _ in range(5):
        assert (await connecter(client, second_facteur=telephone.faux())).status_code == 401
    # Verrouillé : même le bon code attend.
    assert (await connecter(client, second_facteur=telephone.code())).status_code == 429


async def test_mot_de_passe_oublie_demande_aussi_le_second_code(
    client: AsyncClient, sms: FauxSms, monkeypatch: pytest.MonkeyPatch
) -> None:
    telephone, _ = await activer(client, monkeypatch, await inscrire(client))
    await demander_code(client)
    code_sms = sms.dernier_code()

    async def reinitialiser(**autres: Any) -> Any:
        return await client.post(
            f"{AUTH}/reinitialisation",
            json={"telephone": NUMERO, "code": code_sms, "mot_de_passe": NOUVEAU, **autres},
        )

    # Le SMS seul ne suffit pas : une carte SIM se vole ou se fait réattribuer.
    sans_second = await reinitialiser()
    assert sans_second.status_code == 401
    assert sans_second.json()["detail"]["code"] == "second_facteur_requis"
    faux = await reinitialiser(second_facteur=telephone.faux())
    assert faux.status_code == 401 and faux.json()["detail"]["code"] == "second_facteur_invalide"
    # Rien n'a changé, et le code SMS reste valable.
    assert (await connecter(client, second_facteur=telephone.code())).status_code == 200
    reussie = await reinitialiser(second_facteur=telephone.code())
    assert reussie.status_code == 200, reussie.text
    assert revendications(reussie.json())["amr"] == ["pwd", "otp"]
    assert (await connecter(client, NOUVEAU, second_facteur=telephone.code())).status_code == 200
    assert (await reinitialiser(second_facteur=telephone.code())).status_code == 400  # SMS usé


async def test_le_code_sms_brule_apres_cinq_seconds_codes_faux(
    client: AsyncClient, sms: FauxSms, monkeypatch: pytest.MonkeyPatch
) -> None:
    telephone, _ = await activer(client, monkeypatch, await inscrire(client))
    await demander_code(client)
    corps = {"telephone": NUMERO, "code": sms.dernier_code(), "mot_de_passe": NOUVEAU}
    for _ in range(5):
        essai = await client.post(
            f"{AUTH}/reinitialisation", json={**corps, "second_facteur": telephone.faux()}
        )
        assert essai.status_code == 401
    trop_tard = await client.post(
        f"{AUTH}/reinitialisation", json={**corps, "second_facteur": telephone.code()}
    )
    assert trop_tard.status_code == 400
    assert (await connecter(client, second_facteur=telephone.code())).status_code == 200


async def test_retirer_le_second_code(
    app: FastAPI, client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    compte = await inscrire(client)
    sans = await client.post(
        f"{SECOND}/retrait",
        json={"mot_de_passe": MOT_DE_PASSE, "code": "123456"},
        headers=entete(compte),
    )
    assert sans.status_code == 409
    telephone, session = await activer(client, monkeypatch, compte)

    for corps in (
        {"mot_de_passe": "pas-le-bon", "code": telephone.code()},
        {"mot_de_passe": MOT_DE_PASSE, "code": telephone.faux()},
    ):
        refus = await client.post(f"{SECOND}/retrait", json=corps, headers=entete(session))
        assert refus.status_code == 400, refus.text
    retrait = await client.post(
        f"{SECOND}/retrait",
        json={"mot_de_passe": MOT_DE_PASSE, "code": telephone.code()},
        headers=entete(session),
    )
    assert retrait.status_code == 200, retrait.text
    assert retrait.json()["utilisateur"]["second_facteur_actif"] is False
    assert revendications(retrait.json())["amr"] == ["pwd"]
    # La session d'avant est fermée ; la connexion ne demande plus que le mot de passe.
    vieille = await client.post(
        f"{AUTH}/rafraichir", json={"jeton_rafraichissement": session["jeton_rafraichissement"]}
    )
    assert vieille.status_code == 401
    simple = await connecter(client)
    assert simple.status_code == 200 and revendications(simple.json())["amr"] == ["pwd"]
    async with app.state.sessions() as base:
        utilisateur = await base.scalar(select(Utilisateur))
        assert utilisateur is not None
        assert utilisateur.second_facteur_secret is None and utilisateur.second_facteur_pas is None


async def test_l_exploitant_retire_le_second_code_d_un_telephone_perdu(
    app: FastAPI, client: AsyncClient, sms: FauxSms, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, session = await activer(client, monkeypatch, await inscrire(client))
    # Sans son téléphone, la personne est dehors : ni connexion, ni mot de passe oublié.
    assert (await connecter(client)).status_code == 401
    secours = await code_de_secours(NUMERO, database_url=URL)
    bloque = await client.post(
        f"{AUTH}/reinitialisation",
        json={"telephone": NUMERO, "code": secours, "mot_de_passe": NOUVEAU},
    )
    assert bloque.status_code == 401

    assert await retirer_second_facteur(NUMERO, database_url=URL) is True
    assert await retirer_second_facteur(NUMERO, database_url=URL) is False  # déjà retiré
    with pytest.raises(LookupError):
        await retirer_second_facteur("76 99 99 99", database_url=URL)

    # Ses sessions sont fermées ; elle revient avec son mot de passe seul.
    vieille = await client.post(
        f"{AUTH}/rafraichir", json={"jeton_rafraichissement": session["jeton_rafraichissement"]}
    )
    assert vieille.status_code == 401
    revenue = await connecter(client)
    assert revenue.status_code == 200 and revendications(revenue.json())["amr"] == ["pwd"]
    async with app.state.sessions() as base:
        retraits = (
            await base.execute(
                select(JournalAudit.details).where(JournalAudit.action == "second_facteur.retire")
            )
        ).all()
        ouvertes = await base.scalars(
            select(JetonRafraichissement.second_facteur).where(
                JetonRafraichissement.revoque_le.is_(None)
            )
        )
        assert list(ouvertes) == [False]
    assert [details for (details,) in retraits] == [{"par": "ligne de commande"}]


async def test_sans_second_code_rien_ne_change(
    app: FastAPI, client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    compte = await inscrire(client)
    # Un code envoyé à un compte qui n'en a pas est ignoré.
    assert (await connecter(client, second_facteur="123456")).status_code == 200
    # Un code mal formé est refusé par le schéma.
    assert (await connecter(client, second_facteur="12a456")).status_code == 422

    # Supprimer son compte efface aussi la clé du second code.
    _, session = await activer(client, monkeypatch, compte)
    suppression = await client.post(
        f"{AUTH}/suppression", json={"mot_de_passe": MOT_DE_PASSE}, headers=entete(session)
    )
    assert suppression.status_code == 204
    async with app.state.sessions() as base:
        utilisateur = await base.scalar(select(Utilisateur))
        assert utilisateur is not None and utilisateur.est_actif is False
        assert utilisateur.second_facteur_secret is None
        assert utilisateur.second_facteur_actif_le is None
