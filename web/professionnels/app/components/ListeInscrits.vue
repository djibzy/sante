<script setup lang="ts">
import type { Inscrit } from '~/types/professionnels'

// Les inscrits d'une formation, lus à la demande : des noms et des numéros.
const props = defineProps<{ chemin: string, nombre: number }>()
const { appeler } = useApiProfessionnels()
const inscrits = ref<Inscrit[] | null>(null)
const erreur = ref('')
async function voir() {
  erreur.value = ''
  try {
    inscrits.value = await appeler<Inscrit[]>(props.chemin)
  } catch (e) {
    erreur.value = messageErreur(e)
  }
}
</script>

<template>
  <div class="inscrits">
    <button v-if="!inscrits" type="button" class="bouton bouton-secondaire" @click="voir">Voir les {{ nombre > 1 ? `${nombre} inscrits` : 'inscriptions (1)' }}</button>
    <p v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</p>
    <ul v-if="inscrits">
      <li v-for="i in inscrits" :key="i.telephone">
        <strong>{{ i.nom }}</strong>, <a :href="`tel:${i.telephone}`">{{ formaterTelephone(i.telephone) }}</a>
        <span v-if="i.precision" class="texte-libre"><br>{{ i.precision }}</span>
      </li>
    </ul>
  </div>
</template>

<style scoped>
.inscrits { margin-top: 10px; }
ul { margin: 0; padding-left: 1.2em; display: grid; gap: 6px; }
</style>
