from pydantic_settings import SettingsConfigDict

from socle.settings import ParametresService

# Donné dans Comptes (comptes.outils attribuer-role) : le propriétaire de Campagnes. Le rôle
# « admin » du socle ne le remplace pas : administrer les serveurs ne donne pas accès à
# l'annuaire des bénévoles. Les autres rôles sont des habilitations locales (table membres).
ROLE_PROPRIETAIRE = "campagnes:proprietaire"


class ParametresCampagnes(ParametresService):
    model_config = SettingsConfigDict(env_prefix="CAMPAGNES_", env_file=".env", extra="ignore")

    database_url: str = "postgresql+asyncpg://postgres@localhost:5432/campagnes"

    nom_service: str = "Yasal Santé"
    # Affichés dans la notice lue avant toute demande d'accès. Vides : la notice se présente
    # comme un projet à faire valider, et le dit.
    responsable_traitement: str = ""
    contact_donnees: str = ""

    # Plafonds, vérifiés par un compteur dans la transaction (coût constant).
    profils_max: int = 1000
    affectations_max: int = 20000
    activites_max_par_campagne: int = 60

    # Données nominatives d'une campagne (missions, relevés) : fermées en écriture ce nombre de
    # jours après sa fin. Valeur du pilote, à faire valider.
    conservation_jours: int = 30
    # Une demande d'accès refusée ou sans suite n'est plus gardée après ce délai.
    demandes_conservation_jours: int = 30
