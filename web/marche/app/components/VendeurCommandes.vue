<script setup lang="ts">
import type { BoutiqueVendeur, CommandeVendeur } from '~/types/marche'

const props = defineProps<{ boutique: BoutiqueVendeur }>()
const emit = defineEmits<{ change: [] }>()
const { appeler } = useApiMarche()
const terminees = ref(false)
const commandes = ref<CommandeVendeur[]>([])
const annulation = ref('')
const motif = ref('')
const { erreur, message, envoi, charge, agir, ouvrir } = useActions(async () => {
  commandes.value = await appeler<CommandeVendeur[]>(`/api/v1/vendeur/boutiques/${props.boutique.id}/commandes`, { query: { terminees: terminees.value } })
})
onMounted(ouvrir)
watch(terminees, ouvrir)
async function passer(c: CommandeVendeur, statut: 'prete' | 'remise' | 'annulee') {
  const fait = await agir(async () => {
    await appeler(`/api/v1/vendeur/commandes/${c.id}/statut`, { method: 'POST', body: { statut, motif: statut === 'annulee' ? motif.value : '' } })
    annulation.value = motif.value = ''
    return { prete: `${c.reference} est prête : le client est prévenu s'il a relié Telegram.`, remise: `${c.reference} est remise.`, annulee: `${c.reference} est annulée.` }[statut]
  })
  if (fait) emit('change')
}
const ETATS = { recue: 'À préparer', prete: 'Prête', remise: 'Remise', annulee: 'Annulée' }
</script>

<template>
  <div>
    <div class="titre-section">
      <h2>{{ terminees ? 'Commandes terminées' : 'Commandes à préparer' }}</h2>
      <button type="button" class="bouton bouton-discret" @click="terminees = !terminees">{{ terminees ? 'En cours' : 'Terminées' }}</button>
    </div>
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>
    <p v-if="!charge && !erreur" class="aide" role="status">Chargement…</p>
    <p v-else-if="charge && !commandes.length" class="carte vide">
      {{ terminees ? 'Aucune commande terminée.' : 'Aucune commande pour le moment.' }}
      <template v-if="!terminees"><br><NuxtLink to="/compte">Relier Telegram pour être prévenu de chaque commande</NuxtLink></template>
    </p>
    <ul class="liste-nue commandes">
      <li v-for="c in commandes" :key="c.id" class="carte bloc">
        <div class="tete">
          <h3>{{ c.reference }}</h3>
          <span class="pastille" :class="{ 'pastille-accent': c.statut === 'recue', 'pastille-succes': c.statut === 'prete' }">{{ ETATS[c.statut] }}</span>
        </div>
        <p class="aide">{{ formaterDateHeure(c.cree_le) }}</p>
        <ul class="liste-nue lignes">
          <li v-for="(l, i) in c.lignes" :key="i"><strong>{{ l.quantite }} ×</strong> {{ l.nom }}<template v-if="l.choix"> ({{ l.choix }})</template></li>
        </ul>
        <p>
          <strong>{{ prixF(c.total_produits + c.frais_livraison) }}</strong> à encaisser, {{ PAIEMENTS[c.paiement] }}<br>
          {{ c.mode === 'livraison' ? 'À livrer' : 'Retrait en boutique' }}<template v-if="c.adresse"> : {{ c.adresse }}</template><br>
          {{ c.nom }}<template v-if="c.telephone">, <a :href="`tel:${c.telephone}`">{{ formaterTelephone(c.telephone) }}</a></template>
        </p>
        <p v-if="c.motif" class="aide">Motif : {{ c.motif }}</p>
        <form v-if="annulation === c.id" @submit.prevent="passer(c, 'annulee')">
          <div class="champ">
            <label :for="`motif-${c.id}`">Pourquoi annuler ? Le client lira ce message.</label>
            <input :id="`motif-${c.id}`" v-model="motif" required minlength="3" maxlength="300" placeholder="Produit épuisé">
          </div>
          <div class="boutons">
            <button type="submit" class="bouton annuler" :disabled="envoi">Annuler la commande</button>
            <button type="button" class="bouton bouton-discret" @click="annulation = ''">Garder</button>
          </div>
        </form>
        <div v-else-if="c.statut === 'recue' || c.statut === 'prete'" class="boutons">
          <button v-if="c.statut === 'recue'" type="button" class="bouton bouton-jaune" :disabled="envoi" @click="passer(c, 'prete')">Marquer comme prête</button>
          <button v-else type="button" class="bouton" :disabled="envoi" @click="passer(c, 'remise')">Remise au client</button>
          <button type="button" class="bouton bouton-discret danger" @click="annulation = c.id; motif = ''">Annuler</button>
        </div>
      </li>
    </ul>
  </div>
</template>

<style scoped>
.commandes { display: grid; gap: 14px; grid-template-columns: repeat(auto-fill, minmax(min(100%, 330px), 1fr)); align-items: start; }
.tete { display: flex; justify-content: space-between; align-items: center; gap: 10px; }
h3 { margin: 0; }
.lignes { margin-bottom: 12px; }
.commandes li > p { overflow-wrap: anywhere; }
.annuler, .annuler:hover { background: var(--danger); }
</style>
