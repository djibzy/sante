<script setup lang="ts">
import type { Chiffrage } from '~/types/commandes'

defineProps<{ chiffrage: Chiffrage | null; enCours?: boolean }>()
const { livraison } = usePanier()
// Un cadeau livré se règle avant son départ : la personne qui le reçoit n'a rien à payer.
const { cadeau } = useCadeau()
const quand = computed(() => (cadeau.value.actif && livraison.value.mode === 'livraison' ? 'avant la livraison' : 'à la livraison'))
</script>

<template>
  <div v-if="chiffrage" class="recap" :class="{ attente: enCours }" aria-live="polite">
    <p v-if="livraison.mode === 'livraison' && chiffrage.livraison_offerte" class="offerte">
      Livraison offerte pour ce panier.
    </p>
    <div v-else-if="livraison.mode === 'livraison' && chiffrage.manque_livraison_offerte && chiffrage.livraison_offerte_des" class="vers-offerte">
      <p>Plus que <strong>{{ formaterFcfa(chiffrage.manque_livraison_offerte) }}</strong> d'articles pour la livraison offerte.</p>
      <span class="jauge" aria-hidden="true"><span :style="{ width: `${Math.min(100, Math.round(100 * (1 - chiffrage.manque_livraison_offerte / chiffrage.livraison_offerte_des)))}%` }" /></span>
    </div>
    <dl class="montants">
      <div><dt>Articles</dt><dd>{{ formaterFcfa(chiffrage.sous_total) }}</dd></div>
      <div>
        <dt>Livraison</dt>
        <dd>{{ chiffrage.frais_livraison ? formaterFcfa(chiffrage.frais_livraison) : chiffrage.livraison_offerte ? 'Offerte' : 'Gratuit' }}</dd>
      </div>
      <div v-if="chiffrage.remise" class="remise">
        <dt>Réduction {{ chiffrage.code_promo }}</dt><dd>− {{ formaterFcfa(chiffrage.remise) }}</dd>
      </div>
      <div class="total">
        <dt>{{ chiffrage.acompte ? 'Total' : `Total à payer ${quand}` }}</dt><dd>{{ formaterFcfa(chiffrage.total) }}</dd>
      </div>
      <template v-if="chiffrage.acompte">
        <div class="acompte">
          <dt>Acompte à la confirmation <small>non remboursable</small></dt><dd>{{ formaterFcfa(chiffrage.acompte) }}</dd>
        </div>
        <div><dt>Reste {{ quand }}</dt><dd>{{ formaterFcfa(chiffrage.total - chiffrage.acompte) }}</dd></div>
      </template>
    </dl>
    <p class="aide">
      {{ livraison.mode === 'livraison' ? 'Livraison prévue vers le' : 'Prêt à retirer vers le' }}
      {{ formaterDate(chiffrage.date_estimee) }}, confirmé par téléphone{{ chiffrage.acompte ? ", si l'acompte est réglé dès notre appel" : '' }}.
    </p>
  </div>
</template>

<style scoped>
.recap { transition: opacity 0.2s; }
.montants { margin: 0; display: grid; gap: 6px; }
.recap.attente { opacity: 0.55; }
.recap div { display: flex; justify-content: space-between; gap: 12px; }
.recap dt { color: var(--texte-doux); }
.recap dd { margin: 0; font-weight: 650; white-space: nowrap; }
.recap .remise dd { color: var(--succes); }
.recap .total { padding-top: 8px; margin-top: 4px; border-top: 1px solid var(--bordure); }
.recap .total dt { color: var(--texte); font-weight: 700; }
.recap .total dd { font-size: 1.25rem; font-weight: 800; color: var(--primaire); }
.recap .acompte dt { color: var(--texte); font-weight: 650; }
.recap .acompte small { display: block; color: var(--texte-doux); font-weight: 400; }
.recap .aide { margin: 4px 0 0; }
.offerte { margin: 0 0 10px; padding: 8px 12px; border-radius: 10px; background: var(--succes-clair); color: var(--succes); font-weight: 700; }
.vers-offerte { display: grid !important; gap: 6px; margin-bottom: 10px; }
.vers-offerte p { margin: 0; font-size: 0.92rem; }
.jauge { display: block; height: 8px; border-radius: 999px; background: var(--fond-doux); overflow: hidden; }
.jauge span { display: block; height: 100%; border-radius: inherit; background: var(--succes); }
</style>
