from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import SettingsConfigDict

from socle.settings import ParametresService, ParametresSms
from socle.telephones import normaliser_telephone

ROLE_ADMIN_BOUTIQUE = "boutique:admin"
# Atelier : voit la file de fabrication (sans les téléphones des clients), rien d'autre.
ROLE_ATELIER = "boutique:atelier"
# Partenaire (atelier de couture, imprimeur) : ne voit que les commandes qu'on lui confie.
ROLE_PARTENAIRE = "boutique:partenaire"
# Soignant ou structure dont le statut a été vérifié : il paie le prix professionnel.
ROLE_PRO = "boutique:pro"


class ParametresBoutique(ParametresService, ParametresSms):
    model_config = SettingsConfigDict(env_prefix="BOUTIQUE_", env_file=".env", extra="ignore")

    database_url: str = "postgresql+asyncpg://postgres@localhost:5432/boutique"

    # Documents (devis, puis factures) : coordonnées et mentions à compléter avant l'ouverture.
    coordonnees: str = "Bamako, Mali"
    mentions_legales: str = ""  # RCCM, NIF, régime fiscal : à faire valider par le comptable
    conditions_devis: str = (
        "Prix en francs CFA. Paiement à la livraison. Délai de fabrication confirmé à "
        "l'acceptation du devis."
    )
    validite_devis_jours: int = 30

    # Acompte des articles faits à la demande, en pourcentage de leur prix, arrondi à la centaine
    # de FCFA ; 0 : pas d'acompte. Non remboursable. Sont faits à la demande les articles des
    # postes listés (brodés, imprimés, cousus : ils ne se revendent pas) et tout article
    # personnalisé ; les kits, assemblés à partir du stock, n'en demandent pas.
    acompte_pourcent: int = Field(50, ge=0, le=100)
    acompte_postes: list[str] = ["broderie", "impression", "couture"]
    # Rappels SMS, envoyés entre 9 h et 19 h (heure de Bamako) : acompte attendu depuis 2 puis
    # 7 jours ; devis sans réponse qui expire dans 3 jours ou moins ; commande prête, pas encore
    # retirée à la boutique, depuis 3 puis 7 jours.
    relances_acompte_jours: list[int] = [2, 7]
    relance_devis_jours: int = 3
    relances_retrait_jours: list[int] = [3, 7]

    # Demandes non traitées (commandes à confirmer, devis demandés) par numéro, sur 24 heures.
    demandes_max_par_telephone: int = 5

    # Numéros de l'équipe prévenus par SMS de chaque commande ou demande de devis (liste JSON,
    # ex. ["76 00 00 00"]) ; vide : personne n'est prévenu, l'équipe regarde l'écran Gestion.
    telephones_equipe: list[str] = []

    @field_validator("telephones_equipe")
    @classmethod
    def _numeros_e164(cls, numeros: list[str]) -> list[str]:
        return [normaliser_telephone(numero) for numero in numeros]

    # Service Comptes sur le réseau interne (ex. http://comptes:8000) et clé partagée entre
    # services : la gestion y ajoute les membres de l'équipe et les partenaires. Vides : la page
    # « Équipe et partenaires » le dit, et les rôles se donnent en ligne de commande.
    url_comptes: str = ""
    cle_services: SecretStr = SecretStr("")

    # Adresse publique de la boutique, pour les liens de suivi envoyés par SMS.
    url_publique: str = ""

    # Photos des produits envoyées par l'équipe : dossier sur le serveur (volume Docker en
    # production) et taille maximale d'un envoi.
    dossier_medias: str = "medias"
    taille_max_photo: int = 8 * 1024 * 1024
    # Fichier Excel des articles, avec ses photos collées (boutique.import_catalogue).
    taille_max_import: int = 40 * 1024 * 1024

    # Paiement mobile en ligne : « aucun » (paiement à la livraison seulement), « cinetpay », ou
    # « simulation » pour les essais (refusée en production).
    paiement_mobile: Literal["aucun", "cinetpay", "simulation"] = "aucun"
    cinetpay_apikey: SecretStr = SecretStr("")
    cinetpay_site_id: str = ""
    cinetpay_canaux: str = "MOBILE_MONEY"
