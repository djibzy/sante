from pydantic import SecretStr
from pydantic_settings import SettingsConfigDict

from socle.settings import ParametresService

# Équipe : promotions, inscriptions, questions, publication.
ROLE_ADMIN_FORMATION = "formation:admin"
# Professionnel de santé qui relit les questions : sans lui, rien ne se publie.
ROLE_RELECTEUR = "formation:relecteur"


class ParametresFormation(ParametresService):
    model_config = SettingsConfigDict(env_prefix="FORMATION_", env_file=".env", extra="ignore")

    database_url: str = "postgresql+asyncpg://postgres@localhost:5432/formation"
    url_publique: str = ""  # adresse du site, citée dans les annonces

    # Annonces par le bot Telegram, tenu par le service Comptes. Vides : rien n'est envoyé.
    url_comptes: str = ""
    cle_services: SecretStr = SecretStr("")

    # Un quiz qui ferme est rappelé ce nombre d'heures avant à qui ne l'a pas passé.
    rappel_fermeture_heures: int = 3

    # Une réponse partie à temps sur un réseau lent n'est pas perdue.
    grace_secondes: int = 3
