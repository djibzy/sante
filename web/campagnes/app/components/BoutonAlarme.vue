<script setup lang="ts">
// « Me prévenir » : ajoute la mission à l'agenda du téléphone avec une alarme. Le téléphone
// sonne à l'heure choisie, même application fermée et sans réseau.
const props = defineProps<{ missionId: string; jour: string | null }>()
const { telecharger } = useApiCampagnes()
const ouvert = ref(false)
const avant = ref(60)
const erreur = ref('')
const DELAIS = [
  { valeur: 0, libelle: 'À l\'heure' }, { valeur: 15, libelle: '15 minutes avant' },
  { valeur: 30, libelle: '30 minutes avant' }, { valeur: 60, libelle: '1 heure avant' },
  { valeur: 120, libelle: '2 heures avant' }, { valeur: 1440, libelle: 'La veille' },
]
const id = computed(() => `alarme-${props.missionId}`)

async function ajouter() {
  erreur.value = ''
  try {
    await telecharger(`/api/v1/espace-benevole/missions/${props.missionId}/agenda.ics?avant=${avant.value}`, `mission-${props.jour ?? 'a-venir'}.ics`)
    ouvert.value = false
  } catch (e) {
    erreur.value = messageApi(e)
  }
}
</script>

<template>
  <div v-if="jour" class="alarme">
    <button v-if="!ouvert" type="button" class="bouton bouton-discret" @click="ouvert = true">⏰ Me prévenir</button>
    <div v-else class="boutons">
      <div class="champ">
        <label :for="id">Alarme</label>
        <select :id="id" v-model.number="avant">
          <option v-for="d in DELAIS" :key="d.valeur" :value="d.valeur">{{ d.libelle }}</option>
        </select>
      </div>
      <button type="button" class="bouton bouton-secondaire bouton-petit" @click="ajouter">Ajouter à mon agenda</button>
      <button type="button" class="bouton bouton-discret" @click="ouvert = false">Annuler</button>
    </div>
    <p v-if="ouvert" class="aide">Ouvrez le fichier téléchargé : votre téléphone l'ajoute à l'agenda et sonnera à l'heure choisie.</p>
    <p v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</p>
  </div>
</template>

<style scoped>
.alarme .champ { margin: 0; min-width: 170px; }
.alarme .boutons { align-items: flex-end; }
</style>
