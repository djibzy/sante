<script setup lang="ts">
import type { BoutiqueVendeur, Ventes } from '~/types/marche'

// Ce qui a été remis au client, donc encaissé, mois par mois ; le tableau s'ouvre dans Excel.
const props = defineProps<{ boutique: BoutiqueVendeur }>()
const { appeler, telecharger } = useApiMarche()
const nomMois = new Intl.DateTimeFormat('fr-FR', { month: 'long', year: 'numeric', timeZone: 'UTC' })
const debut = new Date()
const MOIS = Array.from({ length: 12 }, (_, i) => {
  const jour = new Date(Date.UTC(debut.getUTCFullYear(), debut.getUTCMonth() - i, 1))
  return { cle: jour.toISOString().slice(0, 7), nom: nomMois.format(jour) }
})
const mois = ref(MOIS[0]!.cle)
const ventes = ref<Ventes | null>(null)
const chemin = computed(() => `/api/v1/vendeur/boutiques/${props.boutique.id}/ventes`)
const { erreur, envoi, charge, agir, ouvrir } = useActions(async () => {
  ventes.value = await appeler<Ventes>(chemin.value, { query: { mois: mois.value } })
})
onMounted(ouvrir)
watch(mois, ouvrir)
const enregistrer = () => agir(() => telecharger(`${chemin.value}.csv?mois=${mois.value}`, `ventes-${mois.value}.csv`))
</script>

<template>
  <div>
    <div class="titre-section"><h2>Mes ventes</h2></div>
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <div class="champ mois">
      <label for="v-mois">Mois</label>
      <select id="v-mois" v-model="mois">
        <option v-for="m in MOIS" :key="m.cle" :value="m.cle">{{ m.nom }}</option>
      </select>
    </div>
    <p v-if="!charge && !erreur" class="aide" role="status">Chargement…</p>
    <template v-else-if="ventes">
      <dl class="chiffres">
        <div v-if="mois === MOIS[0]!.cle" class="carte bloc"><dt>Aujourd'hui</dt><dd>{{ prixF(ventes.aujourdhui) }}</dd></div>
        <div class="carte bloc"><dt>Ce mois</dt><dd>{{ prixF(ventes.total) }}</dd><dd class="aide">Mois d'avant : {{ prixF(ventes.mois_precedent) }}</dd></div>
        <div class="carte bloc"><dt>Commandes remises</dt><dd>{{ ventes.commandes }}</dd><dd class="aide">{{ pluriel(ventes.annulees, 'annulée') }}</dd></div>
        <div class="carte bloc"><dt>Livraisons encaissées</dt><dd>{{ prixF(ventes.livraison) }}</dd></div>
      </dl>
      <p class="aide">Seules les commandes marquées « Remise au client » comptent. La livraison est à part.</p>
      <template v-if="ventes.produits.length">
        <h3>Ce qui se vend le mieux</h3>
        <div class="carte bloc meilleurs"><ol class="liste-nue">
          <li v-for="p in ventes.produits" :key="p.nom"><span>{{ p.quantite }} × {{ p.nom }}</span><span class="prix">{{ prixF(p.montant) }}</span></li>
        </ol></div>
        <button type="button" class="bouton bouton-secondaire" :disabled="envoi" @click="enregistrer">Télécharger pour Excel</button>
      </template>
      <p v-else class="carte vide">Aucune vente ce mois.</p>
    </template>
  </div>
</template>

<style scoped>
.mois { max-width: 260px; }
.chiffres { display: grid; gap: 12px; margin: 0 0 12px; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); }
.chiffres dt { color: var(--texte-doux); }
.chiffres dd { margin: 0; }
.chiffres dd:not(.aide) { font-size: 1.4rem; font-weight: 800; font-variant-numeric: tabular-nums; }
h3 { margin: 22px 0 10px; }
.meilleurs { margin-bottom: 16px; }
.meilleurs li { display: flex; justify-content: space-between; gap: 12px; padding: 7px 0; }
.meilleurs li + li { border-top: 1px solid var(--bordure); }
.meilleurs span:first-child { min-width: 0; overflow-wrap: anywhere; }
.meilleurs .prix { white-space: nowrap; }
</style>
