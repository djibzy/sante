<script setup lang="ts">
import type { Annonce } from '~/types/professionnels'

defineProps<{ annonce: Annonce }>()
</script>

<template>
  <article class="carte bloc annonce">
    <slot name="etat" />
    <h2>{{ annonce.titre }}</h2>
    <p class="aide">{{ annonce.structure }} · {{ annonce.lieu }}</p>
    <p class="texte-libre">{{ annonce.description }}</p>
    <dl>
      <template v-if="annonce.contrat"><dt>Contrat</dt><dd>{{ annonce.contrat }}</dd></template>
      <template v-if="nomCout(annonce.cout_fcfa)"><dt>Coût</dt><dd>{{ nomCout(annonce.cout_fcfa) }}</dd></template>
      <template v-if="annonce.debut_le"><dt>Début</dt><dd>{{ formaterDate(annonce.debut_le) }}</dd></template>
      <template v-if="annonce.fin_le"><dt>Fin</dt><dd>{{ formaterDate(annonce.fin_le) }}</dd></template>
      <template v-if="annonce.date_limite"><dt>Répondre avant le</dt><dd>{{ formaterDate(annonce.date_limite) }}</dd></template>
      <template v-if="!annonce.inscriptions_ouvertes"><dt>Inscriptions</dt><dd>Pas encore ouvertes</dd></template>
      <template v-if="annonce.inscription_ici && annonce.publique"><dt>S'inscrire</dt><dd><NuxtLink :to="`/formations/${annonce.id}`">Par le formulaire du catalogue</NuxtLink></dd></template>
      <template v-if="annonce.lien"><dt>Site</dt><dd class="texte-libre"><a :href="annonce.lien" target="_blank" rel="noopener">{{ annonce.lien }}</a></dd></template>
      <dt>Contact</dt><dd class="texte-libre">{{ annonce.contact }}</dd>
      <template v-if="annonce.metiers.length"><dt>Pour</dt><dd>{{ annonce.metiers.map(nomMetier).join(' ; ') }}</dd></template>
    </dl>
    <slot />
  </article>
</template>

<style scoped>
.annonce h2 { margin: 0 0 2px; font-size: 1.2rem; }
dl { display: grid; grid-template-columns: auto 1fr; gap: 4px 14px; margin: 0 0 12px; }
dt { color: var(--texte-doux); }
dd { margin: 0; font-weight: 600; }
</style>
