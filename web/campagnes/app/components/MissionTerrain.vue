<script setup lang="ts">
import type { Mission } from '~/types/campagnes'

// Un rendez-vous de terrain, pour le bénévole : où, quand, et deux boutons. La réponse part tout
// de suite et se change tant que la mission l'accepte.
const props = defineProps<{ mission: Mission; couleur?: string | null }>()
const emit = defineEmits<{ repondu: [] }>()
const { appeler } = useApiCampagnes()
const envoi = ref(false)
const erreur = ref('')
const change = ref(false)
const ouverte = computed(() => props.mission.peut_repondre && !!props.mission.jour && (!props.mission.reponse || change.value))

async function repondre(reponse: 'accepter' | 'decliner') {
  erreur.value = ''
  envoi.value = true
  try {
    await appeler(`/api/v1/espace-benevole/missions/${props.mission.id}/reponse`, {
      method: 'POST', body: { reponse, revision_attendue: props.mission.revision },
    })
    change.value = false
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    envoi.value = false
    emit('repondu')
  }
}
</script>

<template>
  <article class="carte terrain">
    <VisuelMission :titre="mission.titre" :nature="mission.libelle_nature" :jour="mission.jour" :couleur="couleur" />
    <div class="corps">
      <h2>{{ mission.titre }}</h2>
      <LieuEtHeure :jour="mission.jour" :debut="mission.heure_debut" :fin="mission.heure_fin" :lieu="mission.lieu" :referent="mission.referent" />
      <div v-if="ouverte" class="reponses">
        <button type="button" class="bouton" :disabled="envoi" @click="repondre('accepter')">Je viens</button>
        <button type="button" class="bouton bouton-secondaire" :disabled="envoi" @click="repondre('decliner')">Je ne peux pas</button>
      </div>
      <div v-else-if="mission.reponse" class="repondu" role="status">
        <strong>{{ mission.reponse === 'acceptee' ? 'Vous venez. Merci !' : 'Vous ne venez pas.' }}</strong>
        <button v-if="mission.peut_repondre" type="button" class="bouton bouton-discret" @click="change = true">Changer</button>
      </div>
      <p v-else-if="!mission.jour" class="aide">Votre référent doit encore fixer la date.</p>
      <BoutonAlarme v-if="mission.reponse === 'acceptee' && !change" :mission-id="mission.id" :jour="mission.jour" />
      <p v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</p>
    </div>
  </article>
</template>

<style scoped>
.terrain { padding: 0; margin: 14px 0; }
.corps { display: grid; gap: 12px; padding: 14px 16px 16px; }
.terrain h2 { margin: 0; font-size: 1.25rem; }
.terrain p { margin: 0; }
.reponses { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
.reponses .bouton { padding-inline: 8px; }
.repondu { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px; }
</style>
