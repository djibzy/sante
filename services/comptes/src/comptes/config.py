from pydantic import SecretStr
from pydantic_settings import SettingsConfigDict

from socle.settings import ParametresService, ParametresSms

# Rôles de l'équipe : mot de passe plus long, choisi à la réinitialisation ou au changement.
ROLE_AIDE = "comptes:aide"  # aide les personnes bloquées (écran « Aider une personne »)
ROLES_EQUIPE = frozenset(
    {
        "admin",
        ROLE_AIDE,
        "boutique:admin",
        "boutique:atelier",
        "boutique:partenaire",
        "prestations:admin",
        "prestations:terrain",
        "campagnes:proprietaire",
        "formation:admin",
        "formation:relecteur",
        "professionnels:admin",
        "professionnels:moderateur",
        "marche:admin",
        "annuaire:admin",
        "annuaire:verificateur",
    }
)
LONGUEUR_EQUIPE = 12


class ParametresComptes(ParametresService, ParametresSms):
    model_config = SettingsConfigDict(env_prefix="COMPTES_", env_file=".env", extra="ignore")

    database_url: str = "postgresql+asyncpg://postgres@localhost:5432/comptes"
    jwt_cle_privee: str | None = None  # clé privée Ed25519 (PEM) ; obligatoire en production
    duree_jeton_acces_minutes: int = 15
    duree_jeton_rafraichissement_jours: int = 30
    cookie_domaine: str | None = None  # ex. ".mondomaine.ml" pour partager entre sous-domaines
    cookie_securise: bool = True
    region_telephone: str = "ML"  # région par défaut pour lire les numéros locaux
    tentatives_max: int = 5
    verrouillage_minutes: int = 15
    version_conditions: str = "2026-11"

    # Mot de passe oublié : code à 6 chiffres envoyé par SMS.
    code_validite_minutes: int = 10
    code_essais_max: int = 5
    codes_par_heure: int = 3  # par compte : le SMS coûte, et ne doit pas servir à harceler

    # Second facteur : le nom montré par l'application d'authentification à côté du code.
    second_facteur_emetteur: str = "Yasal Santé"
    # Chiffre au repos la clé du second code (voir comptes.coffre) : 64 caractères
    # hexadécimaux, tirés au hasard par infra/installer.sh. Obligatoire en production. Perdue ou
    # changée, plus aucun second code ne se vérifie (retrait par l'exploitant, compte par compte).
    second_facteur_cle: SecretStr = SecretStr("")

    # Bot Telegram (voir comptes.telegram et docs/telegram.md) : le jeton donné par BotFather,
    # secret, et l'identifiant public du bot, sans « @ » (ex. YasalSanteBot). Vides : pas de bot,
    # les codes partent par SMS.
    telegram_jeton: SecretStr = SecretStr("")
    telegram_bot: str = ""
    telegram_api: str = "https://api.telegram.org"
    # Adresse HTTPS de la mini-app de vente (https://boutique.<domaine>/telegram) : le bouton du
    # bot l'ouvre. Vide : pas de bouton.
    telegram_mini_app: str = ""
    # L'espace étudiants (https://formation.<domaine>/telegram), même principe : la commande
    # /etudiants l'ouvre. Vide : le bot n'en parle pas.
    telegram_mini_app_formation: str = ""
    # La boutique de la communauté, plusieurs vendeurs (https://marche.<domaine>/telegram) : la
    # commande /marche l'ouvre. Vide : le bot n'en parle pas.
    telegram_mini_app_marche: str = ""
    # Les autres outils, ouverts dans le navigateur par le menu du bot (/start et /menu). Adresses
    # HTTPS. Vides : le menu ne les montre pas.
    telegram_site_campagnes: str = ""
    telegram_site_professionnels: str = ""
    telegram_site_prestations: str = ""
    # L'annuaire des centres : paraît dans le menu quand il a assez de centres (il le dit).
    telegram_site_annuaire: str = ""
    # WhatsApp de l'équipe, chiffres seuls (22370000000). Vide : le bot n'en parle pas.
    whatsapp: str = ""
    # Les données signées qu'une mini-app présente pour ouvrir une session valent ce temps-là.
    telegram_mini_app_secondes: int = 3600
    # Liaison d'un compte à Telegram : le lien donné dans « Mon compte » vaut ce temps-là.
    telegram_liaison_minutes: int = 15

    # Clé partagée avec les autres services (Campagnes…) pour écrire aux comptes reliés par le
    # bot (route /interne, fermée par Caddy depuis l'extérieur). Vide : la route refuse tout.
    cle_services: SecretStr = SecretStr("")
    # Formation reçoit ce qui se passe dans les groupes qu'elle tient (comptes.groupes) : entrées
    # et boutons appuyés. Vide : le bot reste muet dans tous les groupes.
    url_formation: str = ""
    # L'annuaire, par le réseau interne : le bot y cherche un centre ; Comptes lui annonce un compte
    # supprimé, ou un nom et un numéro changés. Vide : le bot ne cherche pas.
    url_annuaire: str = ""

    # Numéro confirmé (code par SMS, ou numéro partagé dans Telegram) : toujours proposé. Exigé, un
    # rôle d'équipe ne se donne plus à un numéro non confirmé, et les sites le demandent à
    # l'inscription. À n'allumer qu'avec un compte SMS : sans SMS ni Telegram, on resterait bloqué.
    numero_exige: bool = False

    # Relais SMS des rappels (voir comptes.relais_sms) : un service qui écrit par le bot peut
    # joindre un texte court ; les comptes non reliés à Telegram le reçoivent par SMS. Éteint par
    # défaut : un SMS coûte. Plafond par compte et par jour, toutes sources confondues.
    sms_relais_actif: bool = False
    sms_relais_par_jour: int = 2

    @property
    def telegram_actif(self) -> bool:
        return bool(self.telegram_jeton.get_secret_value() and self.telegram_bot)
