<script setup lang="ts">
import type { Profil } from '~/types/professionnels'

// Se rendre disponible : un accord de plus, donné ici et retiré d'un geste.
const props = defineProps<{ profil: Profil, agir: (action: () => Promise<string | void>) => Promise<boolean>, envoi: boolean }>()
const { appeler } = useApiProfessionnels()
const { utilisateur } = useSession()
const contact = ref('')
const ouvert = ref(false)
function commencer() {
  contact.value = utilisateur.value ? formaterTelephone(utilisateur.value.telephone) : ''
  ouvert.value = true
}
async function dire(disponible: boolean) {
  const reussi = await props.agir(async () => {
    await appeler('/api/v1/moi/disponibilite', { method: 'PUT', body: { disponible, contact: disponible ? contact.value : '' } })
    return disponible ? 'C\'est noté : l\'équipe sait que vous cherchez un poste.' : 'C\'est noté : vous n\'êtes plus dans la liste.'
  })
  if (reussi) ouvert.value = false
}
</script>

<template>
  <section class="carte bloc" aria-labelledby="titre-poste">
    <h2 id="titre-poste">Je cherche un poste</h2>
    <template v-if="profil.disponible_le">
      <p><span class="pastille pastille-succes">Oui</span> depuis le {{ formaterDate(profil.disponible_le) }}. L'équipe peut vous appeler au {{ formaterTelephone(profil.disponible_contact) }}.</p>
      <button type="button" class="bouton bouton-secondaire" :disabled="envoi" @click="dire(false)">Je ne cherche plus</button>
    </template>
    <form v-else-if="ouvert" @submit.prevent="dire(true)">
      <div class="champ"><label for="contact-poste">Où vous appeler</label><input id="contact-poste" v-model="contact" type="tel" inputmode="tel" required maxlength="30"></div>
      <p class="aide">La gestion verra votre nom, votre métier, votre ville et ce numéro. Elle ne donne votre nom à un employeur qu'après votre accord. Sans nouvelle de vous, cela s'arrête au bout de trois mois.</p>
      <div class="boutons">
        <button type="submit" class="bouton" :disabled="envoi">J'accepte, je cherche un poste</button>
        <button type="button" class="bouton bouton-discret" @click="ouvert = false">Annuler</button>
      </div>
    </form>
    <template v-else>
      <p>Dites-le, et l'équipe pense à vous quand une clinique cherche votre métier.</p>
      <button type="button" class="bouton bouton-secondaire" @click="commencer">Je cherche un poste</button>
    </template>
  </section>
</template>
