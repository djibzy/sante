from pydantic import SecretStr
from pydantic_settings import SettingsConfigDict

from socle.settings import ParametresService

# Gestion : annonces, réglages, équipe, journal. Ne lit pas les diplômes.
ROLE_ADMIN_PROFESSIONNELS = "professionnels:admin"
# Modérateur : lit les diplômes, valide les professionnels, modère le canal.
ROLE_MODERATEUR = "professionnels:moderateur"


class ParametresProfessionnels(ParametresService):
    model_config = SettingsConfigDict(env_prefix="PROFESSIONNELS_", env_file=".env", extra="ignore")

    database_url: str = "postgresql+asyncpg://postgres@localhost:5432/professionnels"
    url_publique: str = ""  # adresse du site, citée dans les messages

    # Messages par le bot Telegram et rôles de l'équipe : par le service Comptes.
    url_comptes: str = ""
    cle_services: SecretStr = SecretStr("")

    # Chiffre les photos de diplômes (voir professionnels.coffre) : 64 caractères hexadécimaux,
    # hors de la base. Obligatoire en production. Perdue, les photos ne se lisent plus.
    cle_diplomes: SecretStr = SecretStr("")

    photo_octets_max: int = 10_000_000
    photos_max: int = 3

    # Conservation (professionnels.entretien) : une photo ne sert qu'à la décision.
    photos_jours_apres_decision: int = 30
    refus_jours: int = 90
    disponible_jours: int = 90  # « Je cherche un poste » s'éteint sans nouvelle de la personne
    inscrits_jours_apres_formation: int = 60
    groupes_mois: int = 12  # une discussion anonyme sans nouvelle réponse
    rappel_jours_avant: int = 3  # « Plus que trois jours pour répondre »
    adresses_ip_jours: int = 365
