<script setup lang="ts">
import type { EspacePartenaire } from '~/types/prestations'

// L'écran du partenaire : le linge que nous lui confions, « c'est prêt », et ce que nous lui devons.
// Le linge porte la marque du contrat, jamais le nom de la structure.
useSeoMeta({ title: 'Linge confié', robots: 'noindex' })
const route = useRoute()
const { cle, donnees: espace, erreur, envoi, repondre } = usePageDuLien<EspacePartenaire>(() => `/api/v1/partenaire/${String(route.params.id)}`)
const aLaver = computed(() => (espace.value?.collectes ?? []).filter(c => !c.prete))
const pretes = computed(() => (espace.value?.collectes ?? []).filter(c => c.prete))
</script>

<template>
  <section class="conteneur page-partenaire">
    <h1>{{ espace?.nom ?? 'Linge confié' }}</h1>
    <p v-if="!cle" class="alerte alerte-erreur" role="alert">Ce lien est incomplet. Ouvrez-le depuis le message que nous vous avons envoyé.</p>
    <p v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</p>
    <template v-if="espace">
      <h2>À laver <span class="aide">({{ aLaver.length }})</span></h2>
      <p v-if="!aLaver.length" class="aide">Rien à laver pour nous en ce moment.</p>
      <div class="liste-cartes">
        <article v-for="c in aLaver" :key="c.reference" class="carte lot pile">
          <h3>Linge marqué {{ c.marque }}</h3>
          <p v-if="c.attendue_le"><strong>À rendre le {{ formaterDate(c.attendue_le) }}</strong></p>
          <p class="aide">
            Bon {{ c.reference }}<template v-if="c.deposee_le">, déposé le {{ formaterDateHeure(c.deposee_le) }}</template><template v-if="c.sacs">, {{ c.sacs }} sac{{ c.sacs > 1 ? 's' : '' }}</template><template v-if="c.poids_kg">, {{ c.poids_kg }} kg</template>
          </p>
          <p>{{ c.lignes.map(l => `${l.quantite} ${l.libelle.toLowerCase()}`).join(', ') }}</p>
          <p v-if="c.observations" class="aide">{{ c.observations }}</p>
          <div><button type="button" class="bouton" :disabled="envoi" @click="repondre(`/collectes/${c.reference}/prete`)">C'est prêt</button></div>
        </article>
      </div>
      <template v-if="pretes.length">
        <h2>Prêt, nous passons le prendre</h2>
        <ul class="liste-simple"><li v-for="c in pretes" :key="c.reference">Linge marqué {{ c.marque }}, bon {{ c.reference }}</li></ul>
      </template>
      <h2>Ce que nous vous devons</h2>
      <p v-if="!espace.mois.length" class="aide">Le compte commence au premier linge rendu.</p>
      <ul class="liste-simple">
        <li v-for="m in espace.mois" :key="m.mois" class="carte lot">
          <strong>{{ m.libelle_mois }} : {{ formaterFcfa(m.montant) }}</strong>
          <span class="aide">{{ m.collectes }} lot{{ m.collectes > 1 ? 's' : '' }}, {{ m.pieces }} pièces<template v-if="m.poids_kg">, {{ m.poids_kg }} kg</template>{{ m.incomplet ? '. Un prix manque encore : nous le complétons.' : '' }}</span>
        </li>
      </ul>
    </template>
  </section>
</template>

<style scoped>
.page-partenaire { max-width: 640px; }
h2 { font-size: 1.2rem; margin: 1.4rem 0 10px; }
.lot { padding: 14px 16px; }
.lot h3 { margin: 0; font-size: 1.1rem; }
li.lot .aide { display: block; }
</style>
