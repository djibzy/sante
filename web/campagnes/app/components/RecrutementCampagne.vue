<script setup lang="ts">
import type { Campagne } from '~/types/campagnes'

// Recruter : ouvrir la campagne aux demandes, et le message à envoyer avec le lien d'inscription.
const { reference, campagne, chargerCampagne } = useCampagne()
const { appeler } = useApiCampagnes()
const { moi } = useMoi()
const erreur = ref('')
const message = ref('')
const envoi = ref(false)
const copie = ref(false)

// Le lien d'inscription de la campagne, et un message prêt à envoyer (WhatsApp, SMS).
const lienInscription = computed(() => `${useRequestURL().origin}/demande?campagne=${reference.value}`)
const invitation = computed(() => campagne.value
  ? `Rejoignez la campagne « ${campagne.value.nom} » comme bénévole. Créez votre compte, puis envoyez votre demande ici : ${lienInscription.value}`
  : '')

async function copierInvitation() {
  try {
    await navigator.clipboard.writeText(invitation.value)
    copie.value = true
  } catch {
    copie.value = false
    erreur.value = 'La copie n\'a pas marché : sélectionnez le message et copiez-le à la main.'
  }
}

async function recruter(ouvrir: boolean) {
  if (!campagne.value) return
  erreur.value = message.value = ''
  envoi.value = true
  try {
    campagne.value = await appeler<Campagne>(`/api/v1/campagnes/${reference.value}`, {
      method: 'PATCH',
      body: corpsCadrage({ ...cadrageDe(campagne.value), recrutement_ouvert: ouvrir }, campagne.value.revision),
    })
    message.value = ouvrir ? 'Le recrutement est ouvert : partagez le lien d\'inscription.' : 'Le recrutement est fermé.'
  } catch (e) {
    erreur.value = messageApi(e)
    if (estConflit(e)) await chargerCampagne()
  } finally {
    envoi.value = false
  }
}
</script>

<template>
  <div v-if="campagne" class="carte fiche">
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>
    <h2>Recrutement des bénévoles : {{ campagne.recrutement_ouvert ? 'ouvert' : 'fermé' }}</h2>
    <template v-if="campagne.recrutement_ouvert">
      <p>Toute personne qui a ce lien peut créer son compte et demander à rejoindre cette campagne. Rien ne lui est ouvert avant votre décision.</p>
      <div class="champ invitation">
        <label for="invitation">Message à envoyer</label>
        <textarea id="invitation" readonly rows="3" :value="invitation" />
      </div>
      <p v-if="copie" class="aide" role="status">Message copié.</p>
      <div class="boutons">
        <button type="button" class="bouton bouton-secondaire bouton-petit" @click="copierInvitation">Copier le message</button>
        <NuxtLink v-if="moi?.gere_les_acces" :to="{ path: '/acces', query: { onglet: 'demandes', campagne: reference } }" class="bouton bouton-discret">Voir les demandes</NuxtLink>
        <button type="button" class="bouton bouton-discret" :disabled="envoi" @click="recruter(false)">Fermer le recrutement</button>
      </div>
    </template>
    <template v-else>
      <p>La campagne n'est pas proposée aux personnes qui demandent un espace de bénévole.</p>
      <div class="boutons"><button type="button" class="bouton bouton-secondaire bouton-petit" :disabled="envoi" @click="recruter(true)">Ouvrir le recrutement</button></div>
    </template>
  </div>
</template>

<style scoped>
.fiche .invitation { max-width: 640px; }
.invitation textarea { width: 100%; }
</style>
