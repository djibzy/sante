"""La clé du second code est chiffrée au repos : une copie de la base ne la donne pas."""

import asyncio
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import select, update

from comptes.coffre import PREFIXE, Coffre, lire_cle, nouvelle_cle
from comptes.models import Utilisateur

from .conftest import RACINE, URL, inscrire
from .test_second_facteur import activer, connecter


def test_la_cle_de_chiffrement() -> None:
    cle = nouvelle_cle()
    assert len(lire_cle(cle, "production")) == 32
    with pytest.raises(RuntimeError, match="obligatoire en production"):
        lire_cle("", "production")
    with pytest.raises(ValueError, match="hexadécimal"):
        lire_cle("pas-de-l-hexadecimal", "production")
    with pytest.raises(ValueError, match="32 octets"):
        lire_cle("ab" * 16, "production")
    # Hors production, sans clé : celle du développement, toujours la même.
    assert lire_cle(None, "test") == lire_cle("", "developpement")


def test_le_coffre_lie_la_cle_au_compte() -> None:
    coffre = Coffre(lire_cle(nouvelle_cle(), "production"))
    compte, autre = uuid4(), uuid4()
    garde = coffre.fermer("JBSWY3DPEHPK3PXP", compte)
    assert garde.startswith(PREFIXE) and "JBSWY3DPEHPK3PXP" not in garde
    assert coffre.ouvrir(garde, compte) == "JBSWY3DPEHPK3PXP"
    # Deux chiffrements du même secret diffèrent (nonce tiré au hasard).
    assert coffre.fermer("JBSWY3DPEHPK3PXP", compte) != garde
    # Recopiée sur un autre compte, sous une autre clé, abîmée ou en clair : rien.
    assert coffre.ouvrir(garde, autre) is None
    assert Coffre(lire_cle(nouvelle_cle(), "production")).ouvrir(garde, compte) is None
    assert coffre.ouvrir(garde[:-4] + "AAAA", compte) is None
    assert coffre.ouvrir(PREFIXE + "%%%", compte) is None
    assert coffre.ouvrir("JBSWY3DPEHPK3PXP", compte) is None
    assert coffre.ouvrir(None, compte) is None


async def _secret_garde(app: FastAPI) -> tuple[UUID, str]:
    """Ces deux colonnes seulement : une ancienne version du schéma n'a pas les suivantes."""
    async with app.state.sessions() as base:
        ligne = await base.execute(select(Utilisateur.id, Utilisateur.second_facteur_secret))
        compte_id, garde = ligne.one()
        assert garde
        return compte_id, garde


async def test_la_base_ne_garde_que_la_cle_chiffree(
    app: FastAPI, client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    telephone, _ = await activer(client, monkeypatch, await inscrire(client))
    compte_id, garde = await _secret_garde(app)
    assert garde.startswith(PREFIXE) and telephone.secret not in garde
    assert app.state.coffre.ouvrir(garde, compte_id) == telephone.secret

    # Recopiée depuis un autre compte, la valeur ne se déchiffre pas : aucun code n'est bon.
    autre = await inscrire(client, "76 99 88 77", "Moussa Diarra")
    async with app.state.sessions() as base:
        await base.execute(
            update(Utilisateur)
            .where(Utilisateur.id == compte_id)
            .values(second_facteur_secret=app.state.coffre.fermer(telephone.secret, uuid4()))
        )
        await base.commit()
    assert autre["utilisateur"]["id"] != str(compte_id)
    refusee = await connecter(client, second_facteur=telephone.code())
    assert refusee.status_code == 401
    assert refusee.json()["detail"]["code"] == "second_facteur_invalide"


async def test_la_migration_chiffre_les_cles_existantes(
    app: FastAPI, client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Avant la migration 0005, les clés étaient gardées en clair : elle les chiffre, sans
    que personne n'ait à refaire son second code. Le retour arrière les remet en clair."""
    telephone, _ = await activer(client, monkeypatch, await inscrire(client))
    configuration = Config(str(RACINE / "alembic.ini"))
    configuration.set_main_option("sqlalchemy.url", URL)

    # Alembic ouvre sa propre boucle : il tourne dans un fil à part.
    await asyncio.to_thread(command.downgrade, configuration, "0004")
    try:
        _, en_clair = await _secret_garde(app)
        assert en_clair == telephone.secret
    finally:
        await asyncio.to_thread(command.upgrade, configuration, "head")

    compte_id, garde = await _secret_garde(app)
    assert garde.startswith(PREFIXE) and telephone.secret not in garde
    assert app.state.coffre.ouvrir(garde, compte_id) == telephone.secret
    reussie = await connecter(client, second_facteur=telephone.code())
    assert reussie.status_code == 200, reussie.text
