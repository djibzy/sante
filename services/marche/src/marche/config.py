from pydantic import SecretStr
from pydantic_settings import SettingsConfigDict

from socle.settings import ParametresService

# L'équipe du marché : accepte les boutiques, les vérifie, retire un produit.
ROLE_ADMIN_MARCHE = "marche:admin"
# L'équipe de Bibou prépare ici les commandes de la boutique Bibou.
ROLE_ADMIN_BIBOU = "boutique:admin"


class ParametresMarche(ParametresService):
    model_config = SettingsConfigDict(env_prefix="MARCHE_", env_file=".env", extra="ignore")

    database_url: str = "postgresql+asyncpg://postgres@localhost:5432/marche"
    url_publique: str = ""  # adresse du site, citée dans les messages

    # Messages par le bot Telegram, tenu par le service Comptes. Vides : rien n'est envoyé.
    url_comptes: str = ""
    cle_services: SecretStr = SecretStr("")

    # Bibou, vendeur du marché : l'adresse de son API (réseau interne) et celle de son site
    # (photos). Vide : Bibou ne vend pas ici.
    url_bibou: str = ""
    url_publique_bibou: str = ""
    bibou_minutes: int = 30  # entre deux relectures de son catalogue

    # Commande sans réponse : la boutique est rappelée, puis l'équipe prévenue (en heures).
    rappel_heures: int = 2
    alerte_heures: int = 24

    dossier_medias: str = "medias-marche"
    adresse_medias: str = "/medias"  # la simulation range les siennes dans un sous-dossier
    taille_max_photo: int = 8 * 1024 * 1024
    boutiques_par_compte: int = 3
    conservation_mois: int = 36  # ensuite, une commande finie perd nom, numéro et adresse
