<script setup lang="ts">
import type { Centre } from '~/types/annuaire'

const props = defineProps<{ centre: Centre, type: string, commune: string, services: string, distance?: number | null }>()
const carteOuverte = useCarteOuverte()
const itineraire = computed(() => (carteOuverte ? lienItineraire(props.centre) : ''))
const aujourdhui = computed(() => props.centre.horaires[rangDuJour()])
</script>

<template>
  <li class="centre" :class="`type-${centre.type}`">
    <span class="enseigne">{{ type }}</span>
    <div class="texte">
      <h3><NuxtLink :to="`/centre/${centre.id}`">{{ centre.nom }}</NuxtLink></h3>
      <p><strong v-if="typeof distance === 'number'" class="distance">{{ nomDistance(distance) }}</strong> {{ centre.quartier }}, {{ commune }}<template v-if="centre.repere">. {{ centre.repere }}</template></p>
      <p>{{ services }}</p>
      <p v-if="centre.toujours_ouvert" class="ouvert">Ouvert 24 h/24</p>
      <p v-else>
        <strong :class="centre.ouvert_maintenant ? 'ouvert' : 'ferme'">{{ centre.ouvert_maintenant ? 'Ouvert maintenant' : 'Fermé maintenant' }}</strong><template v-if="aujourdhui">, aujourd'hui {{ nomHoraire(aujourdhui) }}</template>
      </p>
    </div>
    <div class="appel">
      <a :href="`tel:${centre.telephone}`" class="bouton" :aria-label="`Appeler ${numeroCourt(centre.telephone)}, ${centre.nom}`">Appeler {{ numeroCourt(centre.telephone) }}</a>
      <a v-if="itineraire" :href="itineraire" class="bouton bouton-secondaire" target="_blank" rel="noopener" :aria-label="`Itinéraire, ${centre.nom}`">Itinéraire</a>
      <span>Vérifié le {{ formaterDate(centre.verifie_le) }}</span>
      <span v-if="centre.a_confirmer">Appelez avant de vous déplacer</span>
    </div>
  </li>
</template>

<style scoped>
.centre { display: grid; grid-template-columns: 120px minmax(0, 1fr) auto; gap: 20px; align-items: center; overflow: hidden; background: var(--surface); border: 1px solid var(--bordure); border-radius: 16px; }
.enseigne { align-self: stretch; display: grid; place-items: center; min-height: 124px; padding: 10px 4px; background: var(--enseigne); color: #fff; font-weight: 750; font-size: 0.95rem; text-align: center; }
.texte { padding: 14px 0; }
h3 { margin: 0; font-size: 1.2rem; }
h3 a { color: inherit; text-decoration: none; }
h3 a:hover { text-decoration: underline; }
p { margin: 3px 0 0; color: var(--texte-doux); font-size: 0.95rem; overflow-wrap: anywhere; }
.distance { color: var(--texte); }
.ouvert { color: var(--primaire); font-weight: 700; }
.ferme { color: var(--accent-texte); }
.appel { display: grid; gap: 6px; justify-items: end; padding: 14px 20px 14px 0; color: var(--texte-doux); font-size: 0.88rem; }
.appel .bouton { font-size: 1rem; white-space: nowrap; }
@media (max-width: 700px) {
  .centre { grid-template-columns: 74px minmax(0, 1fr); gap: 0 14px; }
  .enseigne { grid-row: span 2; font-size: 0.75rem; }
  .texte { padding: 14px 14px 0 0; }
  .appel { justify-items: start; padding: 10px 14px 14px 0; }
}
</style>
