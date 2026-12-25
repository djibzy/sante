<script setup lang="ts">
import type { ActiviteAPrendre } from '~/types/campagnes'

// Une mission de terrain qui cherche des bénévoles : où, quand, et un bouton. S'inscrire suffit ;
// « Je ne peux pas » rend la place, depuis la mission.
const props = defineProps<{ activite: ActiviteAPrendre; plusieurs?: boolean }>()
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
    <div>
      <h3>{{ activite.titre }}</h3>
      <p><strong>{{ jourLong(activite.jour) }}</strong> {{ creneau(activite.heure_debut, activite.heure_fin) }}</p>
      <p class="aide">
        {{ activite.lieu || 'Lieu à préciser' }}<template v-if="activite.referent"> · avec {{ activite.referent }}</template><template v-if="plusieurs"> · {{ activite.nom_campagne }}</template>
      </p>
    </div>
    <div class="geste">
      <button type="button" class="bouton" :disabled="envoi" :aria-label="`Je participe : ${activite.titre}`" @click="prendre">Je participe</button>
      <span class="aide">{{ activite.libres }} place{{ activite.libres > 1 ? 's' : '' }}</span>
    </div>
    <p v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</p>
  </li>
</template>

<style scoped>
.a-prendre { display: grid; gap: 10px; padding: 14px 16px; }
.a-prendre h3 { margin: 0 0 2px; font-size: 1.1rem; }
.a-prendre p { margin: 0; }
.geste { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 14px; }
</style>
