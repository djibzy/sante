<script setup lang="ts">
import type { Compte, Frequentation } from '~/types/annuaire'

// Ce que les gens ouvrent et cherchent, compté par jour. Aucune personne n'est suivie : ni adresse,
// ni appareil, ni les mots tapés.
useSeoMeta({ title: 'Visites', robots: 'noindex' })
const { appeler } = useApiAnnuaire()
const { nomCommune } = await useReferentiel()
const jours = ref(30)
const vue = ref<Frequentation>()
const { erreur, ouvrir } = useActions(async () => {
  vue.value = await appeler<Frequentation>('/api/v1/equipe/frequentation', { query: { jours: jours.value } })
})
const sansReponse = computed(() => [...(vue.value?.besoins ?? [])].filter(b => b.sans_reponse).sort((a, b) => b.sans_reponse - a.sans_reponse).slice(0, 10))
const parBesoin = computed(() => {
  const sommes = new Map<string, Compte>()
  for (const b of vue.value?.besoins ?? []) {
    const deja = sommes.get(b.cle)
    sommes.set(b.cle, { cle: b.cle, nom: b.nom, nombre: b.nombre + (deja?.nombre ?? 0) })
  }
  return [...sommes.values()].sort((a, b) => b.nombre - a.nombre)
})
const listes = computed(() => [
  { titre: 'Portes ouvertes sur la page d\'accueil', lignes: vue.value?.portes ?? [] },
  { titre: 'Besoins cherchés', lignes: parBesoin.value },
  { titre: 'Pages vues', lignes: vue.value?.pages ?? [] },
])
const part = (liste: Compte[], n: number) => `${Math.max(2, Math.round((n / Math.max(...liste.map(x => x.nombre))) * 100))}%`
</script>

<template>
  <section class="conteneur etroit ecran">
    <AccesEquipe gestion @pret="ouvrir">
      <OngletsEquipe />
      <h1>Visites</h1>
      <p>Des nombres seulement : nous ne savons pas qui vient, ni les mots tapés.</p>
      <div class="champ periode">
        <label for="jours">Période</label>
        <select id="jours" v-model.number="jours" @change="ouvrir"><option :value="7">7 jours</option><option :value="30">30 jours</option><option :value="90">3 mois</option><option :value="365">Un an</option></select>
      </div>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <template v-if="vue">
        <section class="carte bloc">
          <h2>Besoins restés sans réponse</h2>
          <p v-if="!sansReponse.length">Aucun : chaque besoin cherché a trouvé un centre.</p>
          <ul v-else>
            <li v-for="b in sansReponse" :key="`${b.cle}-${b.commune}`"><span>{{ b.nom }}, {{ b.commune ? nomCommune(b.commune) : 'toutes les communes' }}</span><strong>{{ b.sans_reponse }}</strong></li>
          </ul>
          <p v-if="sansReponse.length" class="aide">Ce sont les centres à chercher en premier.</p>
        </section>
        <section v-for="l in listes" :key="l.titre" class="carte bloc">
          <h2>{{ l.titre }}</h2>
          <p v-if="!l.lignes.length">Rien encore sur cette période.</p>
          <ul v-else>
            <li v-for="x in l.lignes" :key="x.cle"><span>{{ x.nom }}</span><strong>{{ x.nombre }}</strong><i :style="{ width: part(l.lignes, x.nombre) }" /></li>
          </ul>
        </section>
      </template>
    </AccesEquipe>
  </section>
</template>

<style scoped>
.periode { max-width: 220px; }
ul { display: grid; gap: 12px; margin: 0 0 8px; padding: 0; list-style: none; }
li { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 4px 12px; }
i { grid-column: 1 / -1; height: 8px; border-radius: 0 4px 4px 0; background: var(--primaire); }
h2 { margin: 0 0 12px; }
</style>
