<script setup lang="ts">
// Annonce de la coordination par Telegram, aux bénévoles ou à l'équipe d'une campagne. Seules
// les personnes qui ont relié leur compte au bot la reçoivent ; le texte n'est pas gardé.
const props = defineProps<{ reference: string }>()
const { appeler } = useApiCampagnes()
const disponible = ref<boolean | null>(null)
const ouverte = ref(false)
const texte = ref('')
const destinataires = ref<'benevoles' | 'equipe' | 'tous'>('benevoles')
const erreur = ref('')
const message = ref('')
const envoi = ref(false)

onMounted(async () => {
  try {
    disponible.value = (await appeler<{ telegram: boolean }>('/api/v1/annonces')).telegram
  } catch {
    disponible.value = false
  }
})

async function envoyer() {
  erreur.value = message.value = ''
  envoi.value = true
  try {
    const bilan = await appeler<{ destinataires: number, sur_telegram: number, sans_telegram: number }>(
      `/api/v1/campagnes/${props.reference}/annonces`,
      { method: 'POST', body: { texte: texte.value, destinataires: destinataires.value } },
    )
    message.value = `Annonce envoyée : ${bilan.sur_telegram} personne${bilan.sur_telegram > 1 ? 's' : ''} la reçoi${bilan.sur_telegram > 1 ? 'vent' : 't'} dans Telegram.`
      + (bilan.sans_telegram ? ` ${bilan.sans_telegram} n'${bilan.sans_telegram > 1 ? 'ont' : 'a'} pas encore relié Telegram (« Mon compte » → « Relier Telegram »).` : '')
    texte.value = ''
    ouverte.value = false
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    envoi.value = false
  }
}
</script>

<template>
  <div v-if="disponible" class="annonce">
    <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <form v-if="ouverte" class="carte" @submit.prevent="envoyer">
      <h3>Annonce par Telegram</h3>
      <div class="champ">
        <label for="annonce-a">À qui</label>
        <select id="annonce-a" v-model="destinataires">
          <option value="benevoles">Les bénévoles de la campagne</option>
          <option value="equipe">L'équipe (direction, responsables des bénévoles)</option>
          <option value="tous">Tout le monde</option>
        </select>
      </div>
      <div class="champ">
        <label for="annonce-texte">Message</label>
        <textarea id="annonce-texte" v-model="texte" rows="4" maxlength="500" required />
        <span class="aide">{{ texte.length }}/500. Aucune information de santé ni sur une personne : le message part dans Telegram.</span>
      </div>
      <div class="boutons">
        <button type="submit" class="bouton" :disabled="envoi || !texte.trim()">Envoyer l'annonce</button>
        <button type="button" class="bouton bouton-discret" :disabled="envoi" @click="ouverte = false">Annuler</button>
      </div>
    </form>
    <button v-else type="button" class="bouton bouton-secondaire" @click="ouverte = true">Envoyer une annonce par Telegram</button>
  </div>
</template>

<style scoped>
.annonce { display: grid; gap: 8px; margin-bottom: 16px; }
.annonce form { display: grid; gap: 8px; }
.boutons { display: flex; flex-wrap: wrap; gap: 8px; }
</style>
