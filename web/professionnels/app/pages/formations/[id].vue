<script setup lang="ts">
import type { Formation } from '~/types/professionnels'

// Une formation, à une adresse qui se partage (WhatsApp, Telegram).
const route = useRoute()
const { data: formation, error } = await useCatalogueFetch<Formation>(`/api/v1/formations/${encodeURIComponent(String(route.params.id))}`)
// 422 : l'adresse a été mal recopiée.
const absente = computed(() => [404, 422].includes(error.value?.statusCode ?? 0))
if (absente.value && import.meta.server) setResponseStatus(useRequestEvent()!, 404)
useHead({ titleTemplate: null })
useSeoMeta({
  title: () => `${formation.value?.titre ?? 'Formation introuvable'} – Yasal Santé`,
  description: () => formation.value?.description.slice(0, 180),
  ogTitle: () => formation.value?.titre,
  ogDescription: () => formation.value && `${formation.value.structure}, ${ouSuivre(formation.value)}`,
})
</script>

<template>
  <section class="conteneur etroit">
    <p><NuxtLink to="/formations">Toutes les formations</NuxtLink></p>
    <template v-if="formation">
      <EtatFormation :etat="formation.etat" />
      <span v-if="formation.mise_en_avant" class="aide"> Annonce payée par l'organisateur</span>
      <h1>{{ formation.titre }}</h1>
      <p class="accroche">{{ formation.structure }}, {{ ouSuivre(formation) }}</p>
      <dl class="carte bloc">
        <dt>Début</dt><dd>{{ formation.debut_le ? formaterDate(formation.debut_le) : 'Date à venir' }}</dd>
        <template v-if="formation.fin_le"><dt>Fin</dt><dd>{{ formaterDate(formation.fin_le) }}</dd></template>
        <dt>Lieu</dt><dd>{{ formation.lieu }}</dd>
        <template v-if="nomCout(formation.cout_fcfa)"><dt>Prix</dt><dd>{{ nomCout(formation.cout_fcfa) }}</dd></template>
        <dt>Pour</dt><dd>{{ pourQui(formation) }}</dd>
        <dt>Thème</dt><dd>{{ nomTheme(formation.theme) }}</dd>
      </dl>
      <p class="texte-libre">{{ formation.description }}</p>
      <p v-if="formation.etat !== 'termine'"><ChartePartager :titre="formation.titre" :detail="`${formation.structure}, ${formation.debut_le ? formaterDate(formation.debut_le) : ouSuivre(formation)}`" libelle="Partager cette formation" /></p>
      <div v-if="formation.etat !== 'termine'" class="carte bloc">
        <h2>S'inscrire ou se renseigner</h2>
        <p v-if="precision(formation)">{{ precision(formation) }}.</p>
        <p v-else-if="formation.etat === 'clos'">Les inscriptions sont closes.</p>
        <FormulaireInscription v-if="formation.inscription_ici && formation.etat === 'ouvert'" :formation="formation.id" />
        <p class="texte-libre">Auprès de l'organisateur : <strong>{{ formation.contact }}</strong></p>
        <a v-if="formation.lien" :href="formation.lien" target="_blank" rel="noopener nofollow" class="bouton">Ouvrir la page de la formation</a>
      </div>
      <p class="aide">Yasal Santé relaie cette annonce. Vérifiez auprès de l'organisateur avant de payer.</p>
    </template>
    <template v-else-if="absente">
      <h1>Cette formation n'est plus dans le catalogue</h1>
      <p>Elle a été retirée, ou l'adresse est incomplète.</p>
    </template>
    <div v-else class="alerte alerte-erreur" role="alert">Le catalogue ne répond pas. Vérifiez votre connexion, puis rechargez la page.</div>
  </section>
</template>

<style scoped>
h1 { margin: 12px 0 6px; overflow-wrap: anywhere; }
.accroche { font-size: 1.15rem; }
dl { display: grid; grid-template-columns: auto minmax(0, 1fr); gap: 8px 18px; margin-top: 0; }
dt { color: var(--texte-doux); }
dd { margin: 0; font-weight: 600; overflow-wrap: anywhere; }
</style>
