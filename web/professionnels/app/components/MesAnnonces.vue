<script setup lang="ts">
import type { Annonce } from '~/types/professionnels'

// Proposer une annonce, la suivre, la corriger après un refus : pour un membre (emplois et
// formations) et pour un employeur (`employeur` : offres d'emploi seulement).
const props = defineProps<{ employeur?: boolean }>()
const base = props.employeur ? '/api/v1/employeurs/annonces' : '/api/v1/annonces'
const { appeler } = useApiProfessionnels()
const { saisie, reprendre, corps } = useSaisieAnnonce()
const miennes = ref<Annonce[]>([])
const corrigee = ref<Annonce | null>(null)
const { erreur, message, envoi, charge, agir, ouvrir } = useActions(async () => {
  miennes.value = await appeler<Annonce[]>(props.employeur ? base : `${base}/miennes`)
})
onMounted(ouvrir)

function corriger(a: Annonce) {
  reprendre(a)
  corrigee.value = a
  erreur.value = message.value = ''
  void nextTick(() => document.getElementById('titre')?.focus())
}
function abandonner() {
  corrigee.value = null
  reprendre()
}
async function envoyer() {
  const a = corrigee.value
  const reussi = await agir(async () => {
    await appeler(a ? `${base}/${a.id}` : base, { method: a ? 'PUT' : 'POST', body: corps() })
    return a ? 'Annonce corrigée et renvoyée à l\'équipe.' : 'Annonce envoyée. L\'équipe la relit avant de la publier.'
  })
  if (reussi) abandonner()
}
const trouvee = (a: Annonce) => agir(async () => {
  await appeler(`${base}/${a.id}/pourvue`, { method: 'POST' })
  return `« ${a.titre} » ne se voit plus. Merci de l'avoir dit.`
})
</script>

<template>
  <div>
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>
    <form v-if="charge" class="carte bloc" @submit.prevent="envoyer">
      <template v-if="corrigee">
        <h2>Corriger « {{ corrigee.titre }} »</h2>
        <p v-if="corrigee.motif" class="alerte alerte-info">L'équipe a répondu : {{ corrigee.motif }}</p>
      </template>
      <ChampsAnnonce v-model="saisie" :type-fixe="employeur || !!corrigee" />
      <div class="boutons">
        <button type="submit" class="bouton" :disabled="envoi">{{ corrigee ? 'Corriger et renvoyer' : 'Envoyer à l\'équipe' }}</button>
        <button v-if="corrigee" type="button" class="bouton bouton-discret" @click="abandonner">Annuler</button>
      </div>
    </form>
    <template v-if="miennes.length">
      <h2>Mes annonces</h2>
      <ul class="liste-simple">
        <li v-for="a in miennes" :key="a.id" class="carte bloc">
          <span class="pastille" :class="a.statut === 'publiee' ? 'pastille-succes' : 'pastille-attente'">{{ STATUTS_ANNONCE[a.statut] }}</span>
          <strong> {{ a.titre }}</strong>
          <p v-if="a.motif" class="suite">Pourquoi : {{ a.motif }}</p>
          <div v-if="a.statut === 'refusee' || a.statut === 'proposee'" class="boutons suite">
            <button type="button" class="bouton bouton-secondaire" :aria-label="`Corriger « ${a.titre} »`" @click="corriger(a)">{{ a.statut === 'refusee' ? 'Corriger et renvoyer' : 'Corriger' }}</button>
          </div>
          <div v-else-if="a.statut === 'publiee'" class="boutons suite">
            <button type="button" class="bouton bouton-secondaire" :disabled="envoi" @click="trouvee(a)">{{ a.type === 'emploi' ? 'Le poste est pourvu' : 'La formation est complète' }}</button>
          </div>
          <ListeInscrits v-if="a.inscrits" :chemin="`${base}/${a.id}/inscrits`" :nombre="a.inscrits" />
        </li>
      </ul>
    </template>
  </div>
</template>

<style scoped>
.pastille { margin-right: 6px; }
.suite { margin: 10px 0 0; }
</style>
