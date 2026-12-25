/** Indicateurs de la boutique sur une période (tableau de bord de l'équipe). */
export interface TableauDeBord {
  du: string
  au: string
  ventes: {
    commandes_recues: number
    commandes_livrees: number
    chiffre_affaires: number
    panier_moyen: number | null
    encaisse: number
    encaisse_par_moyen: Record<string, number>
    cartes_vendues: number // cartes cadeaux, comprises dans l'encaissé
    paye_par_carte: number // payé avec elles : déjà encaissé à leur vente
    encaisse_en_ligne: number
    rembourse: number
    a_encaisser: number
    annulees: number
  }
  devis: { demandes: number, envoyes: number, acceptes: number, refuses: number, taux_acceptation: number | null }
  delais: { confirmation_heures: number | null, livraison_jours: number | null, a_l_heure: number | null }
  clients: { clients: number, nouveaux: number, avis_publies: number, note_moyenne: number | null, avis_a_relire: number }
  meilleures_ventes: { produit_slug: string | null, libelle: string, quantite: number, montant: number }[]
  // Commandes passées sur la période, hors annulées : tailles dans l'ordre XS < S < M …
  tailles: { produit_slug: string, libelle: string, quantite: number, tailles: { taille: string, quantite: number }[] }[]
  couleurs: { couleur: string, couleur_hex: string | null, quantite: number }[]
  // Articles remis dont le coût est renseigné, remises déduites, livraison à part.
  marge: {
    ventes: number, cout: number, marge: number, pieces_sans_cout: number,
    produits: { produit_slug: string, libelle: string, quantite: number, ventes: number, cout: number, marge: number }[]
  }
  // Visites comptées sans suivre personne : étapes de l'achat, et pages où les visites s'arrêtent.
  frequentation: {
    etapes: { code: string, libelle: string, nombre: number }[]
    pages: { page: string, libelle: string, produit_slug: string | null, vues: number, sorties: number }[]
  }
  alertes: {
    a_traiter: number, acomptes_attendus: number, en_retard: number, stock_bas: number,
    sms_en_echec: number, paiements_a_verifier: number, a_rembourser: number, montant_a_rembourser: number, messages_a_lire: number,
  }
  pas: 'jour' | 'semaine'
  serie: { debut: string, chiffre_affaires: number, commandes: number }[]
}
