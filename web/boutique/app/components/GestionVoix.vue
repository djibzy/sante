<script setup lang="ts">
import type { PlaceVocale } from '~/composables/useWhatsapp'

// Messages à écouter en bambara : enregistrés au téléphone par l'équipe, un par place.
const { appeler } = useApiBoutique()
const { reglages } = await useReglagesBoutique()
const PLACES: { cle: PlaceVocale, nom: string, idee: string }[] = [
  { cle: 'accueil', nom: 'Page d\'accueil', idee: 'Bienvenue chez Bibou : ce que nous vendons, comment écrire son nom, où nous trouver.' },
  { cle: 'taille', nom: 'Choisir sa taille', idee: 'Comment se mesurer avec un mètre ruban, et quoi prendre entre deux tailles.' },
  { cle: 'commande', nom: 'Passer sa commande', idee: 'Écrire son nom et son numéro, nous vous rappelons, vous payez ensuite.' },
]
const erreur = ref('')
const message = ref('')
const envoi = ref<PlaceVocale | null>(null)
async function executer(place: PlaceVocale, action: () => Promise<unknown>, fait: string) {
  envoi.value = place
  erreur.value = ''
  message.value = ''
  try {
    await action()
    await refreshNuxtData(CLE_REGLAGES)
    message.value = fait
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    envoi.value = null
  }
}
function envoyer(place: PlaceVocale, evenement: Event) {
  const champ = evenement.target as HTMLInputElement
  const fichier = champ.files?.[0]
  champ.value = '' // le même fichier peut être repris
  if (!fichier) return
  const corps = new FormData()
  corps.append('fichier', fichier)
  void executer(place, () => appeler(`/api/v1/admin/messages-vocaux/${place}`, { method: 'PUT', body: corps }), 'Message enregistré : écoutez-le ci-dessous, il est déjà sur le site.')
}
const retirer = (place: PlaceVocale) => executer(place, () => appeler(`/api/v1/admin/messages-vocaux/${place}`, { method: 'DELETE' }), 'Message retiré.')
</script>

<template>
  <div>
    <p class="aide">Enregistrez un message court (moins d'une minute) avec le dictaphone du téléphone, puis envoyez le fichier : MP3, M4A ou OGG, 3 Mo au plus. Un bouton « Écouter en bambara » apparaît alors à cet endroit du site.</p>
    <p v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</p>
    <p v-if="message" class="alerte alerte-succes" role="status">{{ message }}</p>
    <ul class="places">
      <li v-for="p in PLACES" :key="p.cle" class="carte place">
        <strong>{{ p.nom }}</strong>
        <p class="aide">À dire : {{ p.idee }}</p>
        <MessageVocal v-if="reglages?.messages_vocaux?.[p.cle]" :key="reglages.messages_vocaux[p.cle]" :place="p.cle" />
        <p v-else class="aide">Pas encore de message : rien ne s'affiche à cet endroit.</p>
        <div class="gestes">
          <label class="bouton">
            {{ envoi === p.cle ? 'Envoi…' : reglages?.messages_vocaux?.[p.cle] ? 'Remplacer' : 'Envoyer un enregistrement' }}<span class="visuellement-cache"> : {{ p.nom }}</span>
            <input type="file" accept="audio/*,.mp3,.m4a,.ogg,.opus" class="visuellement-cache" :disabled="envoi !== null" @change="envoyer(p.cle, $event)">
          </label>
          <button v-if="reglages?.messages_vocaux?.[p.cle]" type="button" class="bouton bouton-discret" :disabled="envoi !== null" @click="retirer(p.cle)">Retirer</button>
        </div>
      </li>
    </ul>
  </div>
</template>

<style scoped>
.places { list-style: none; margin: 12px 0; padding: 0; display: grid; gap: 12px; grid-template-columns: repeat(auto-fit, minmax(min(100%, 280px), 1fr)); }
.place { position: relative; padding: 16px; display: grid; gap: 8px; align-content: start; justify-items: start; }
.place p { margin: 0; }
.gestes { display: flex; flex-wrap: wrap; gap: 8px; }
.gestes label:focus-within { outline: 3px solid var(--accent); outline-offset: 2px; }
</style>
