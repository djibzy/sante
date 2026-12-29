<script setup lang="ts">
import type { RapportPublic } from '~/types/campagnes'

// Un rapport, à lire et à reprendre : les chiffres, le récit, ce que l'on a appris, ce qui peut
// servir ailleurs, puis les événements à revoir. Il s'imprime proprement.
const route = useRoute()
const { appeler } = useApiCampagnes()
const rapport = ref<RapportPublic | null>(null)
const erreur = ref('')
useSeoMeta({ title: () => rapport.value?.titre ?? 'Rapport', description: () => rapport.value?.objectif ?? '' })
onMounted(async () => {
  try {
    rapport.value = await appeler<RapportPublic>(`/api/v1/rapports/${String(route.params.reference).toUpperCase()}`)
  } catch (e) {
    erreur.value = messageApi(e)
  }
})
await useApercu('rapport', String(route.params.reference).toUpperCase())
const parties = computed(() => rapport.value
  ? [
      { titre: 'Ce qui s\'est passé', texte: rapport.value.recit },
      { titre: 'Ce que l\'on a appris', texte: rapport.value.appris },
      { titre: 'Ce que vous pouvez reprendre', texte: rapport.value.reutiliser },
    ].filter(p => p.texte)
  : [])
const imprimer = () => window.print()
</script>

<template>
  <article class="conteneur rapport">
    <p class="retour"><NuxtLink to="/rapports">← Tous les rapports</NuxtLink></p>
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <p v-else-if="!rapport" class="aide" role="status">Chargement…</p>
    <template v-else>
      <h1>{{ rapport.titre }}</h1>
      <p class="aide">{{ rapport.nom_campagne }}, par {{ rapport.organisateur }}<template v-if="rapport.commune">, {{ rapport.commune }}</template>, {{ periode(rapport.debut_le, rapport.fin_le) }}</p>
      <p v-if="rapport.objectif"><strong>L'objectif :</strong> {{ rapport.objectif }}</p>
      <dl v-if="rapport.chiffres.length" class="chiffres">
        <div v-for="c in rapport.chiffres" :key="c.libelle" class="carte"><dt>{{ c.libelle }}</dt><dd>{{ c.valeur }}</dd></div>
      </dl>
      <section v-for="p in parties" :key="p.titre">
        <h2>{{ p.titre }}</h2>
        <p class="lignes">{{ p.texte }}</p>
      </section>
      <section v-if="rapport.evenements?.length">
        <h2>Les événements</h2>
        <ul class="evenements">
          <li v-for="e in rapport.evenements" :key="e.id">
            <strong>{{ e.titre }}</strong> <span class="aide">{{ e.libelle_genre }}, {{ jourLong(e.jour) }}<template v-if="e.intervenant">, avec {{ e.intervenant }}</template></span>
            <p v-if="e.compte_rendu" class="lignes">{{ e.compte_rendu }}</p>
            <a v-if="e.rediffusion" :href="e.rediffusion" target="_blank" rel="noopener noreferrer" :aria-label="`Revoir « ${e.titre} »`">Revoir</a>
          </li>
        </ul>
      </section>
      <p class="boutons fin"><ChartePartager :titre="rapport.titre" :detail="`${rapport.nom_campagne}, par ${rapport.organisateur}`" /><button type="button" class="bouton bouton-secondaire" @click="imprimer">Imprimer ou garder en PDF</button></p>
    </template>
  </article>
</template>

<style scoped>
.rapport { max-width: 760px; }
.retour { margin: 0 0 8px; }
.retour a { display: inline-flex; align-items: center; min-height: 44px; font-size: 0.9rem; }
h1 { margin-bottom: 4px; font-size: clamp(1.5rem, 4vw, 2.1rem); overflow-wrap: anywhere; }
h2 { margin: 26px 0 6px; font-size: 1.22rem; }
.lignes { margin: 0; white-space: pre-line; overflow-wrap: anywhere; line-height: 1.65; }
.chiffres { display: grid; gap: 10px; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); margin: 16px 0 0; }
.chiffres div { display: flex; flex-direction: column-reverse; justify-content: flex-end; padding: 12px 14px; }
.chiffres dt { color: var(--texte-doux); font-size: 0.85rem; }
.chiffres dd { margin: 0; font-family: var(--police-titres); font-size: 1.5rem; font-weight: 600; }
.evenements { margin: 0; padding: 0; list-style: none; }
.evenements li { padding: 10px 0; border-top: 1px solid var(--bordure); }
.evenements a { display: inline-flex; align-items: center; min-height: 40px; font-weight: 650; }
.fin { margin: 22px 0 0; }
@media print { .retour, .fin { display: none; } }
</style>
