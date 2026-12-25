<script setup lang="ts">
import type { BoutiqueVendeur, CommandeVendeur, LigneCommande } from '~/types/marche'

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
async function passer(c: CommandeVendeur, statut: 'prete' | 'en_livraison' | 'remise' | 'annulee') {
  const fait = await agir(async () => {
    await appeler(`/api/v1/vendeur/commandes/${c.id}/statut`, { method: 'POST', body: { statut, motif: statut === 'annulee' ? motif.value : '' } })
    if (statut === 'annulee') annulee.value = { ...c, statut, motif: motif.value }
    annulation.value = motif.value = ''
    return { prete: `${c.reference} est prête. Prévenez le client.`, en_livraison: `${c.reference} est en route.`, remise: `${c.reference} est remise.`, annulee: `${c.reference} est annulée.` }[statut]
  })
  if (fait) emit('change')
}
// Un produit manque : le client garde le reste, son total baisse et il est prévenu.
const manquant = ref('')
async function retirer(c: CommandeVendeur, ligne: LigneCommande) {
  const fait = await agir(async () => {
    await appeler(`/api/v1/vendeur/commandes/${c.id}/lignes/${ligne.id}/retrait`, { method: 'POST' })
    manquant.value = ''
    return `${ligne.nom} est retiré de ${c.reference}. Prévenez le client.`
  })
  if (fait) emit('change')
}
const presentes = (c: CommandeVendeur) => c.lignes.filter(l => !l.retiree)

// Une commande annulée quitte la liste : son message pour le client reste proposé en haut.
const annulee = ref<CommandeVendeur | null>(null)
/** Le message à relire puis envoyer soi-même : il part du WhatsApp du vendeur. */
function prevenir(c: CommandeVendeur): string {
  const absents = c.lignes.filter(l => l.retiree).map(l => l.nom).join(', ')
  const total = prixF(c.total_produits + c.frais_livraison)
  const suite = {
    recue: 'est bien reçue, nous la préparons',
    prete: c.mode === 'livraison' ? 'est prête, nous la livrons bientôt' : 'est prête, vous pouvez venir la chercher',
    en_livraison: 'est en route, gardez votre téléphone près de vous',
    remise: 'vous a été remise, merci',
    annulee: `est annulée : ${c.motif}`,
  }[c.statut]
  return lienWhatsApp(
    `Bonjour ${c.nom}, ici ${props.boutique.nom}. Votre commande ${c.reference} ${suite}.`
    + (c.statut === 'annulee' ? '' : `${absents ? ` Il manque : ${absents}.` : ''} Total : ${total}.`), c.telephone)
}
const heures = (c: CommandeVendeur) => Math.floor((Date.now() - new Date(c.cree_le).getTime()) / 3_600_000)
const attente = (c: CommandeVendeur) => {
  const h = heures(c)
  return c.statut !== 'recue' || h < 2 ? '' : h < 48 ? `Attend depuis ${h} h` : `Attend depuis ${Math.floor(h / 24)} jours`
}
const ETATS = { recue: 'À préparer', prete: 'Prête', en_livraison: 'En route', remise: 'Remise', annulee: 'Annulée' }
</script>

<template>
  <div>
    <div class="titre-section">
      <h2>{{ terminees ? 'Commandes terminées' : 'Commandes à préparer' }}</h2>
      <button type="button" class="bouton bouton-discret" @click="terminees = !terminees">{{ terminees ? 'En cours' : 'Terminées' }}</button>
    </div>
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>
    <p v-if="annulee?.telephone" class="alerte alerte-info">
      <a :href="prevenir(annulee)" target="_blank" rel="noopener">Dire à {{ annulee.nom }} que {{ annulee.reference }} est annulée, sur WhatsApp</a>
    </p>
    <p v-if="!charge && !erreur" class="aide" role="status">Chargement…</p>
    <p v-else-if="charge && !commandes.length" class="carte vide">
      {{ terminees ? 'Aucune commande terminée.' : 'Aucune commande pour le moment.' }}
      <template v-if="!terminees"><br><NuxtLink to="/compte">Relier Telegram pour être prévenu de chaque commande</NuxtLink></template>
    </p>
    <ul class="liste-nue commandes">
      <li v-for="c in commandes" :key="c.id" class="carte bloc">
        <div class="tete">
          <h3>{{ c.reference }}</h3>
          <span class="pastille" :class="{ 'pastille-accent': c.statut === 'recue', 'pastille-succes': c.statut === 'prete' || c.statut === 'en_livraison' }">{{ ETATS[c.statut] }}</span>
        </div>
        <p class="aide">{{ formaterDateHeure(c.cree_le) }} <strong v-if="attente(c)" class="danger">{{ attente(c) }}</strong></p>
        <ul class="liste-nue lignes">
          <li v-for="l in c.lignes" :key="l.id">
            <component :is="l.retiree ? 's' : 'span'"><strong>{{ l.quantite }} ×</strong> {{ l.nom }}<template v-if="l.choix"> ({{ l.choix }})</template></component>
            <span v-if="l.retiree" class="aide"> manquait</span>
            <template v-else-if="manquant === c.id">
              <button type="button" class="bouton bouton-discret danger" :disabled="envoi" :aria-label="`Il manque : ${l.nom}`" @click="retirer(c, l)">Il manque</button>
            </template>
          </li>
        </ul>
        <p>
          <strong>{{ prixF(c.total_produits + c.frais_livraison) }}</strong> à encaisser, {{ PAIEMENTS[c.paiement] }}<br>
          {{ c.mode === 'livraison' ? 'À livrer' : 'Retrait en boutique' }}<template v-if="c.zone"> ({{ c.zone }})</template><template v-if="c.adresse"> : {{ c.adresse }}</template><br>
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
        <div v-else-if="c.statut !== 'remise' && c.statut !== 'annulee'" class="boutons">
          <button v-if="c.statut === 'recue'" type="button" class="bouton bouton-jaune" :disabled="envoi" @click="passer(c, 'prete')">Marquer comme prête</button>
          <button v-if="c.statut === 'prete' && c.mode === 'livraison'" type="button" class="bouton bouton-jaune" :disabled="envoi" @click="passer(c, 'en_livraison')">Partie en livraison</button>
          <button v-if="c.statut !== 'recue'" type="button" class="bouton" :disabled="envoi" @click="passer(c, 'remise')">Remise au client</button>
          <a v-if="c.telephone" :href="prevenir(c)" target="_blank" rel="noopener" class="bouton bouton-secondaire">Prévenir sur WhatsApp</a>
          <button v-if="c.statut !== 'en_livraison' && presentes(c).length > 1" type="button" class="bouton bouton-discret" :aria-expanded="manquant === c.id" @click="manquant = manquant === c.id ? '' : c.id">Un produit manque</button>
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
.lignes .bouton { min-height: 44px; }
.commandes li > p { overflow-wrap: anywhere; }
.annuler, .annuler:hover { background: var(--danger); }
</style>
