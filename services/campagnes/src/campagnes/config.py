from pydantic import SecretStr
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
    # Affichés dans la notice lue avant toute demande d'accès. Vides : « Accès »
    # rappelle à l'équipe de les remplir et de faire relire la notice.
    responsable_traitement: str = ""
    contact_donnees: str = ""

    # La charte du bénévole a été relue par la direction : elle ne se présente plus comme un
    # projet.
    charte_validee: bool = False

    # `second_facteur_exige` (socle) : ici, le second code est exigé du propriétaire, de la
    # direction et du responsable des bénévoles (campagnes.acces) ; sans lui, leurs écrans se
    # ferment et « Mon compte » leur dit de l'activer.

    # Plafonds, vérifiés par un compteur dans la transaction (coût constant).
    profils_max: int = 1000
    # 1 000 bénévoles et une mission par jour pendant huit semaines : 56 000. Mesuré à 58 567.
    affectations_max: int = 100_000
    activites_max_par_campagne: int = 60
    signalements_max_par_campagne: int = 2000
    actions_max_par_campagne: int = 200
    risques_max_par_campagne: int = 60
    indicateurs_max_par_campagne: int = 30
    budget_lignes_max: int = 60
    partenariats_max_par_campagne: int = 60

    # Fichiers d'une campagne (supports, scripts, logos) : gardés hors de toute adresse
    # publique, lus par l'API seulement, selon le rôle.
    dossier_fichiers: str = "fichiers"
    fichier_taille_max: int = 20 * 1024 * 1024
    # Une vidéo MP4 peut peser plus : elle s'écrit sur le disque au fil de l'envoi, jamais en
    # mémoire. Caddy laisse passer 210 Mo (infra/Caddyfile).
    video_taille_max: int = 200 * 1024 * 1024
    fichiers_max_par_campagne: int = 200
    fichiers_octets_max_par_campagne: int = 2 * 1024 * 1024 * 1024
    # Les vidéos et leurs miniatures s'effacent ce nombre de jours après la clôture de la
    # campagne, pour ne pas remplir le disque : le temps pour les bénévoles de les récupérer.
    videos_jours_apres_cloture: int = 1
    # L'export d'une campagne embarque ses fichiers tant qu'ils pèsent moins que ceci.
    export_fichiers_octets_max: int = 60 * 1024 * 1024

    # Données nominatives d'une campagne (missions, relevés) : fermées en écriture ce nombre de
    # jours après sa fin. Valeur du pilote, à faire valider.
    conservation_jours: int = 30
    # Une demande d'accès refusée ou sans suite n'est plus gardée après ce délai.
    demandes_conservation_jours: int = 30
    # Une fiche sans mission ni accès, jamais reprise : effacée après ce délai (liste importée
    # dont les personnes ne sont pas venues).
    fiches_sans_suite_jours: int = 90
    # Durée la plus longue pendant laquelle une sauvegarde chiffrée garde une copie (hors du
    # serveur). Dite dans la notice ; à tenir égale au réglage de la sauvegarde.
    sauvegardes_jours: int = 90

    # Bot Telegram (docs/telegram.md) : annonces et rappels partent par le service Comptes, qui
    # tient le bot. Adresse interne de Comptes (http://comptes:8000) et clé partagée entre les
    # services ; vides : pas de message Telegram.
    url_comptes: str = ""
    cle_services: SecretStr = SecretStr("")
    # Heure (UTC, l'heure de Bamako) du rappel des missions du lendemain.
    heure_rappels: int = 18
    # Heure (UTC) du message du matin : « les publications du jour sont prêtes », aux bénévoles
    # d'une campagne qui a un plan digital publié ce jour-là et qui n'y ont encore rien pris.
    # C'est l'heure d'ouverture des missions (`vues.HEURE_OUVERTURE`).
    heure_rappel_matin: int = 10
    # Adresse publique de Campagnes, citée dans ce message (vide : pas de lien).
    adresse_site: str = ""
