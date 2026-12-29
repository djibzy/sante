<script setup lang="ts">
import type { Commande } from '~/types/commandes'

// Articles, montants et réception : commun au suivi du client et à la gestion. `base` (gestion
// seulement) : l'équipe voit aussi l'image du logo à broder, lue par l'API.
defineProps<{ commande: Commande, base?: string }>()
</script>

<template>
  <div class="detail">
    <table class="articles">
      <caption class="visuellement-cache">Articles</caption>
      <thead>
        <tr><th scope="col">Article</th><th scope="col">Qté</th><th scope="col">Montant</th></tr>
      </thead>
      <tbody>
        <tr v-for="ligne in commande.lignes" :key="ligne.id">
          <td>
            {{ ligne.libelle }}
            <span v-if="ligne.personnalisation" class="aide">Texte : « {{ ligne.personnalisation }} »<template v-if="finition(ligne.fil, ligne.ecriture)">, {{ finition(ligne.fil, ligne.ecriture) }}</template></span>
            <span v-if="ligne.logo" class="aide">Logo : {{ ligne.creation ? 'comme sur le dessin' : libelleEmplacement(ligne.emplacement_logo) }}</span>
            <ResumeCreation :creation="ligne.creation" :ouvert="!!base" />
            <EnTeteImprime :en-tete="ligne.en_tete" :debut="ligne.numero_debut" :fin="ligne.numero_fin" />
            <ImageDuFil v-if="ligne.logo && base" :chemin="`${base}/lignes/${ligne.id}/logo`" :description="`Logo du client, ${libelleEmplacement(ligne.emplacement_logo)}`" class="logo-client" />
            <span class="aide">{{ ligne.a_chiffrer ? 'Prix donné dans le devis' : `${formaterFcfa(ligne.prix_unitaire)} l'unité` }}</span>
          </td>
          <td>{{ ligne.quantite }}</td>
          <td>{{ ligne.a_chiffrer ? 'À venir' : formaterFcfa(ligne.montant) }}</td>
        </tr>
      </tbody>
    </table>
    <dl class="montants">
      <div><dt>Articles</dt><dd>{{ formaterFcfa(commande.sous_total) }}</dd></div>
      <div v-if="commande.remise"><dt>{{ commande.code_promo ? `Réduction ${commande.code_promo}` : 'Remise' }}</dt><dd>− {{ formaterFcfa(commande.remise) }}</dd></div>
      <div>
        <dt>{{ commande.mode_livraison === 'livraison' ? `Livraison, ${commande.zone_nom}` : 'Retrait à la boutique' }}</dt>
        <dd>{{ commande.frais_livraison ? formaterFcfa(commande.frais_livraison) : 'Gratuit' }}</dd>
      </div>
      <div class="total"><dt>Total</dt><dd>{{ formaterFcfa(commande.total) }}</dd></div>
      <div v-if="commande.acompte && commande.statut !== 'annulee'">
        <dt>Dont acompte, non remboursable</dt><dd>{{ formaterFcfa(commande.acompte) }}</dd>
      </div>
      <div v-if="commande.acompte_garde"><dt>Acompte gardé (non remboursable)</dt><dd>{{ formaterFcfa(commande.acompte_garde) }}</dd></div>
      <div v-if="commande.montant_paye"><dt>{{ commande.du_au_client && commande.statut === 'annulee' ? 'Payé avant l\'annulation' : 'Déjà payé' }}</dt><dd>{{ formaterFcfa(commande.montant_paye) }}</dd></div>
      <div v-if="commande.rembourse"><dt>Remboursé</dt><dd>{{ formaterFcfa(commande.rembourse) }}</dd></div>
      <div v-if="commande.du_au_client" class="total"><dt>{{ base ? 'À rendre au client' : 'Nous vous devons' }}</dt><dd>{{ formaterFcfa(commande.du_au_client) }}</dd></div>
      <div v-if="commande.montant_paye && commande.reste_a_payer && commande.statut !== 'annulee'"><dt>Reste à payer</dt><dd>{{ formaterFcfa(commande.reste_a_payer) }}</dd></div>
    </dl>
    <p v-if="commande.mode_livraison === 'livraison' && commande.adresse" class="aide">Adresse : {{ commande.adresse }}</p>
  </div>
</template>

<style scoped>
.articles { width: 100%; border-collapse: collapse; }
.articles th { text-align: left; font-size: 0.85rem; color: var(--texte-doux); font-weight: 600; padding: 0 0 6px; }
.articles td { padding: 10px 0; border-top: 1px solid var(--bordure); vertical-align: top; }
.articles td .aide { display: block; }
/* Plus précis que la règle du composant enfant (ImageDuFil). */
.articles td .logo-client { max-width: 120px; margin: 6px 0; background: var(--fond-doux); }
.articles th:not(:first-child), .articles td:not(:first-child) { text-align: right; padding-left: 12px; white-space: nowrap; }
.montants { margin: 12px 0 0; display: grid; gap: 4px; }
.montants div { display: flex; justify-content: space-between; gap: 12px; }
.montants dt { color: var(--texte-doux); }
.montants dd { margin: 0; font-weight: 650; white-space: nowrap; }
.montants .total { border-top: 1px solid var(--bordure); padding-top: 8px; margin-top: 4px; }
.montants .total dt { color: var(--texte); font-weight: 700; }
.montants .total dd { color: var(--primaire); font-size: 1.2rem; font-weight: 800; }
</style>
