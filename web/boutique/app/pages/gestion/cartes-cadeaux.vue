<script setup lang="ts">
// Cartes cadeaux : vendues une fois l'argent reçu, puis suivies. Le code vaut de l'argent : il se
// donne à l'acheteur, et la carte se bloque s'il est perdu.
useSeoMeta({ title: 'Cartes cadeaux', robots: 'noindex' })
interface Carte {
  id: string
  code: string
  montant: number
  solde: number
  acheteur: string
  beneficiaire: string
  moyen: string
  expire_le: string | null
  est_active: boolean
  cree_le: string
}
const MOYENS = { especes: 'Espèces', orange_money: 'Orange Money', moov_money: 'Moov Money', virement: 'Virement', cheque: 'Chèque' }
const { appeler } = useApiBoutique()
const { verifie, autorise } = useEquipe()
const BASE = '/api/v1/admin/cartes-cadeaux'
const cartes = ref<Carte[]>([])
const vendue = ref<Carte | null>(null)
const erreur = ref('')
const envoi = ref(false)
const vierge = () => ({ montant: null as number | null, acheteur: '', beneficiaire: '', moyen: 'especes', reference: '', expire_le: '' })
const vente = reactive(vierge())
const enCirculation = computed(() => cartes.value.filter(c => c.est_active && !finie(c)).reduce((t, c) => t + c.solde, 0))
const dateDuJour = () => new Date().toISOString().slice(0, 10)
const finie = (c: Carte) => !!c.expire_le && c.expire_le < dateDuJour()

async function charger() {
  try {
    cartes.value = await appeler<Carte[]>(BASE)
  } catch (e) {
    erreur.value = messageErreur(e)
  }
}
async function vendre() {
  envoi.value = true
  erreur.value = ''
  vendue.value = null
  try {
    vendue.value = await appeler<Carte>(BASE, { method: 'POST', body: { ...vente, reference: vente.reference || null, expire_le: vente.expire_le || null } })
    Object.assign(vente, vierge())
    await charger()
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    envoi.value = false
  }
}
async function basculer(carte: Carte) {
  envoi.value = true
  erreur.value = ''
  try {
    await appeler(`${BASE}/${carte.id}`, { method: 'PATCH', body: { est_active: !carte.est_active } })
    await charger()
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    envoi.value = false
  }
}
const partage = (c: Carte) => `https://wa.me/?text=${encodeURIComponent(
  `Carte cadeau Bibou de ${formaterFcfa(c.montant)}${c.beneficiaire ? ` pour ${c.beneficiaire}` : ''}. Code : ${c.code}. Il se saisit au panier, en une ou plusieurs fois${c.expire_le ? `, jusqu'au ${formaterDate(c.expire_le)}` : ''}.`,
)}`
function etat(c: Carte): string {
  if (!c.est_active) return 'Bloquée'
  if (!c.solde) return 'Dépensée'
  return finie(c) ? 'Expirée' : c.solde < c.montant ? 'Entamée' : 'Neuve'
}
watch(verifie, () => { if (autorise.value) void charger() }, { immediate: true })
</script>

<template>
  <section class="conteneur cartes-cadeaux">
    <AccesEquipe>
      <h1>Cartes cadeaux</h1>
      <p class="aide">Vendez une carte une fois l'argent reçu. La personne saisit le code au panier, ou vous le donne à la boutique ; ce qu'elle ne dépense pas reste dessus.</p>
      <p v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</p>
      <div v-if="vendue" class="alerte alerte-succes vendue" role="status">
        <p>Carte de {{ formaterFcfa(vendue.montant) }} créée : <strong>{{ vendue.code }}</strong></p>
        <a :href="partage(vendue)" target="_blank" rel="noopener" class="bouton bouton-secondaire">Envoyer le code sur WhatsApp</a>
      </div>

      <form class="carte creation" @submit.prevent="vendre">
        <h2>Vendre une carte</h2>
        <div class="grille">
          <div class="champ"><label for="montant-vente">Montant reçu (FCFA)</label><input id="montant-vente" v-model.number="vente.montant" type="number" inputmode="numeric" min="1000" max="1000000" required placeholder="10000"></div>
          <div class="champ">
            <label for="moyen-vente">Payée par</label>
            <select id="moyen-vente" v-model="vente.moyen"><option v-for="(nom, cle) in MOYENS" :key="cle" :value="cle">{{ nom }}</option></select>
          </div>
          <div class="champ"><label for="reference-vente">N° de transaction (facultatif)</label><input id="reference-vente" v-model="vente.reference" maxlength="80"></div>
          <div class="champ"><label for="acheteur-vente">Acheteur</label><input id="acheteur-vente" v-model="vente.acheteur" required minlength="2" maxlength="120"></div>
          <div class="champ"><label for="beneficiaire-vente">Pour qui (facultatif)</label><input id="beneficiaire-vente" v-model="vente.beneficiaire" maxlength="120"></div>
          <div class="champ"><label for="fin-vente">Dernier jour (facultatif)</label><input id="fin-vente" v-model="vente.expire_le" type="date"><span class="aide">Vide : sans limite.</span></div>
        </div>
        <button type="submit" class="bouton" :disabled="envoi">Créer la carte</button>
      </form>

      <h2>Cartes vendues</h2>
      <p v-if="cartes.length" class="aide">{{ formaterFcfa(enCirculation) }} restent à dépenser par vos clients.</p>
      <p v-else class="aide">Aucune carte vendue pour l'instant.</p>
      <ul class="liste">
        <li v-for="c in cartes" :key="c.id" class="carte element">
          <div class="tete"><strong class="code">{{ c.code }}</strong><span class="pastille" :class="{ 'pastille-attente': !c.est_active || !c.solde }">{{ etat(c) }}</span></div>
          <p>{{ formaterFcfa(c.solde) }} sur {{ formaterFcfa(c.montant) }}</p>
          <p class="aide">Achetée par {{ c.acheteur }}<template v-if="c.beneficiaire">, pour {{ c.beneficiaire }}</template>, le {{ formaterDate(c.cree_le) }}<template v-if="c.expire_le">, valable jusqu'au {{ formaterDate(c.expire_le) }}</template></p>
          <button type="button" class="bouton bouton-secondaire" :disabled="envoi" :aria-label="`${c.est_active ? 'Bloquer' : 'Rouvrir'} la carte ${c.code}`" @click="basculer(c)">{{ c.est_active ? 'Bloquer' : 'Rouvrir' }}</button>
        </li>
      </ul>
    </AccesEquipe>
  </section>
</template>

<style scoped>
.cartes-cadeaux { padding-top: 20px; }
.creation { padding: 16px; display: grid; gap: 12px; margin: 16px 0; }
.creation h2 { margin: 0; font-size: 1.1rem; }
.creation .champ { margin: 0; }
.creation .bouton, .element .bouton { justify-self: start; }
.grille { display: grid; gap: 12px; grid-template-columns: repeat(auto-fit, minmax(min(100%, 200px), 1fr)); align-items: start; }
.vendue { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 8px; }
.vendue p { margin: 0; }
.liste { list-style: none; margin: 0; padding: 0; display: grid; gap: 10px; grid-template-columns: repeat(auto-fill, minmax(min(100%, 320px), 1fr)); }
.element { padding: 14px; display: grid; gap: 6px; align-content: start; }
.element p { margin: 0; }
.tete { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
.code { font-family: ui-monospace, monospace; letter-spacing: 0.04em; }
</style>
