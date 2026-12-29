<script setup lang="ts">
// L'ossature des deux catalogues : le bandeau et sa recherche, l'onglet Campagnes ou Missions, les
// filtres à gauche (repliés sur un téléphone), le nombre de réponses, puis les cartes.
const props = defineProps<{
  titre: string; exemple: string; groupes: GroupeFiltre[]; total: number; unite: [string, string]
  nombre: number; pret: boolean; erreur?: string; masculin?: boolean
}>()
defineEmits<{ effacer: [] }>()
const recherche = defineModel<string>('recherche', { required: true })
const choisis = defineModel<Record<string, string[]>>('choisis', { required: true })
const compte = computed(() => props.total ? `${props.total} ${props.unite[props.total > 1 ? 1 : 0]}` : `${props.masculin ? 'Aucun' : 'Aucune'} ${props.unite[0]}`)
// Ouverts d'office sur un grand écran ; repliés sur un téléphone, où les cartes passent d'abord.
const ouvert = ref(false)
onMounted(() => { ouvert.value = window.matchMedia('(min-width: 860px)').matches })

function basculer(groupe: string, cle: string) {
  const liste = choisis.value[groupe] ?? []
  choisis.value[groupe] = liste.includes(cle) ? liste.filter(c => c !== cle) : [...liste, cle]
}
</script>

<template>
  <div>
    <div class="bandeau">
      <ImageScene scene="ensemble" class="fond" />
      <div class="conteneur dedans">
        <h1>{{ titre }}</h1>
        <form class="recherche" role="search" @submit.prevent>
          <label for="recherche" class="visuellement-cache">Rechercher</label>
          <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14zM16 16l5 5" /></svg>
          <input id="recherche" v-model="recherche" type="search" :placeholder="exemple" autocomplete="off">
        </form>
      </div>
    </div>
    <div class="conteneur">
      <OngletsCatalogue />
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div class="corps">
        <details v-if="groupes.length" class="filtres" :open="ouvert" @toggle="ouvert = ($event.target as HTMLDetailsElement).open">
          <summary>Filtrer<span v-if="nombre" class="pastille">{{ nombre }}</span></summary>
          <fieldset v-for="g in groupes" :key="g.cle">
            <legend>{{ g.titre }}</legend>
            <label v-for="c in g.choix" :key="c.cle" :class="{ vide: !c.n && !choisis[g.cle]?.includes(c.cle) }">
              <input type="checkbox" :checked="choisis[g.cle]?.includes(c.cle)" @change="basculer(g.cle, c.cle)">
              <span>{{ c.nom }}</span><span class="n">{{ c.n }}</span>
            </label>
          </fieldset>
          <button v-if="nombre" type="button" class="bouton bouton-discret bouton-petit" @click="$emit('effacer')">Tout effacer</button>
        </details>
        <div class="resultats">
          <p v-if="!pret && !erreur" class="aide" role="status">Chargement…</p>
          <template v-else-if="pret">
            <p class="compte" role="status">{{ compte }}</p>
            <slot />
            <div v-if="!total" class="carte rien">
              <p>{{ nombre || recherche ? 'Rien ne répond à ces choix.' : 'Rien d\'annoncé pour le moment. Revenez bientôt.' }}</p>
              <button v-if="nombre || recherche" type="button" class="bouton bouton-secondaire bouton-petit" @click="$emit('effacer')">Tout voir</button>
            </div>
          </template>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.bandeau { position: relative; overflow: hidden; margin-top: -16px; background: var(--banco); }
.fond { position: absolute; inset: 0; width: 100%; height: 100%; aspect-ratio: auto; opacity: 0.62; }
.bandeau::after { content: ''; position: absolute; inset: 0; background: linear-gradient(90deg, rgba(29, 26, 23, 0.82), rgba(29, 26, 23, 0.3)); }
.dedans { position: relative; z-index: 1; display: grid; gap: 12px; padding-block: 26px; }
.dedans h1 { margin: 0; color: #fff; font-size: clamp(1.5rem, 4vw, 2.1rem); }
.recherche { position: relative; max-width: 560px; }
.recherche svg { position: absolute; left: 14px; top: 13px; width: 20px; height: 20px; fill: none; stroke: var(--texte-doux); stroke-width: 2.2; stroke-linecap: round; }
.recherche input { width: 100%; min-height: 46px; padding: 0 16px 0 44px; border: 0; border-radius: 999px; background: #fff; color: var(--texte); font: inherit; font-size: max(16px, 1rem); }
.corps { display: grid; gap: 14px; }
.filtres { padding: 0 14px; border: 1px solid var(--bordure); border-radius: 14px; background: var(--surface); }
.filtres summary { display: flex; align-items: center; gap: 8px; min-height: 44px; cursor: pointer; font-weight: 650; list-style: none; }
.filtres summary::-webkit-details-marker { display: none; }
.filtres summary::after { content: ''; width: 7px; height: 7px; margin-left: auto; border: solid currentColor; border-width: 0 2px 2px 0; transform: translateY(-2px) rotate(45deg); }
.filtres[open] summary::after { transform: translateY(2px) rotate(225deg); }
.filtres fieldset { margin: 0; padding: 10px 0; border-top: 1px solid var(--bordure); }
.filtres legend { float: left; width: 100%; margin: 0 0 2px; font-size: 0.82rem; color: var(--texte-doux); }
.filtres label { clear: both; display: flex; align-items: center; gap: 10px; min-height: 40px; cursor: pointer; font-size: 0.93rem; }
.filtres label input { flex: none; width: 19px; height: 19px; margin: 0; accent-color: var(--primaire); }
.filtres .n { margin-left: auto; color: var(--texte-doux); font-size: 0.82rem; }
.filtres .vide span:not(.n) { color: var(--texte-doux); }
.compte { margin: 0 0 10px; font-weight: 650; }
.rien { display: grid; justify-items: start; gap: 8px; }
.rien p { margin: 0; }
@media (min-width: 720px) { .bandeau { margin-top: -24px; } .dedans { padding-block: 40px; } }
@media (min-width: 860px) {
  .corps { grid-template-columns: 236px minmax(0, 1fr); gap: 26px; align-items: start; }
  .corps:not(:has(.filtres)) { grid-template-columns: minmax(0, 1fr); }
}
</style>
