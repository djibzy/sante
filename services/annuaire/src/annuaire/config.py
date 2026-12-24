from pydantic import SecretStr
from pydantic_settings import SettingsConfigDict

from socle.settings import ParametresService

# Gestion : tout ce que fait un vérificateur, retirer une fiche et choisir l'équipe.
ROLE_ADMIN_ANNUAIRE = "annuaire:admin"
# Vérificateur : écrit les fiches, appelle ou visite les centres, met en ligne.
ROLE_VERIFICATEUR = "annuaire:verificateur"


class ParametresAnnuaire(ParametresService):
    model_config = SettingsConfigDict(env_prefix="ANNUAIRE_", env_file=".env", extra="ignore")

    database_url: str = "postgresql+asyncpg://postgres@localhost:5432/annuaire"

    # Rôles de l'équipe : par le service Comptes.
    url_comptes: str = ""
    cle_services: SecretStr = SecretStr("")

    # Au-delà, une fiche revient dans la file de l'équipe et le public est invité à appeler avant
    # de se déplacer.
    jours_de_validite: int = 90

    # L'accueil, le bot et le bas des sites montrent l'annuaire quand chaque commune a au moins ce
    # nombre de centres en ligne : avant, une personne y chercherait en vain.
    centres_par_commune: int = 3

    # Adresse du site, pour le code à scanner des affichettes et les alertes de l'équipe.
    url_publique: str = "http://localhost:3007"
