<script setup lang="ts">
import type { ActiviteAPrendre } from '~/types/campagnes'

// Une mission de terrain qui cherche des bénévoles : où, quand, et un bouton. S'inscrire suffit ;
// « Je ne peux pas » rend la place, depuis la mission.
const props = defineProps<{ activite: ActiviteAPrendre; plusieurs?: boolean; couleur?: string | null }>()
const emit = defineEmits<{ prise: [] }>()
const { appeler } = useApiCampagnes()
const envoi = ref(false)
const erreur = ref('')

async function prendre() {
  erreur.value = ''
  envoi.value = true
  try {
    await appeler(`/api/v1/espace-benevole/activites/${props.activite.id}/participation`, { method: 'POST' })
    emit('prise')
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    envoi.value = false
  }
}
</script>

<template>
  <li class="carte a-prendre">
    <VisuelMission :titre="activite.titre" :nature="activite.libelle_nature" :jour="activite.jour" :couleur="couleur" />
    <div class="corps">
      <h3>{{ activite.titre }}</h3>
      <p v-if="plusieurs" class="aide">{{ activite.nom_campagne }}</p>
      <LieuEtHeure :jour="activite.jour" :debut="activite.heure_debut" :fin="activite.heure_fin" :lieu="activite.lieu" :referent="activite.referent" />
      <div class="geste">
        <button type="button" class="bouton" :disabled="envoi" :aria-label="`Je participe : ${activite.titre}`" @click="prendre">Je participe</button>
        <span class="places" :class="{ peu: activite.libres <= 2 }">
          <span class="libres" aria-hidden="true"><span v-for="n in Math.min(activite.libres, 4)" :key="n">+</span></span>
          {{ activite.libres }} place{{ activite.libres > 1 ? 's' : '' }}
        </span>
      </div>
      <p v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</p>
    </div>
  </li>
</template>

<style scoped>
.a-prendre { padding: 0; }
.corps { display: grid; gap: 8px; padding: 14px 16px 16px; }
.corps h3 { margin: 0; font-size: 1.25rem; }
.corps p { margin: 0; }
.geste { display: flex; flex-wrap: wrap; align-items: center; gap: 10px 14px; margin-top: 4px; }
.geste .bouton { flex: 1 1 150px; }
.places { display: inline-flex; align-items: center; gap: 8px; font-weight: 650; }
.places.peu { color: var(--accent-texte); }
/* Une place libre : un rond à prendre. */
.libres { display: inline-flex; }
.libres span { display: grid; place-items: center; width: 26px; height: 26px; border: 2px dashed currentColor; border-radius: 50%; background: var(--surface); line-height: 1; }
.libres span + span { margin-left: -7px; }
</style>
