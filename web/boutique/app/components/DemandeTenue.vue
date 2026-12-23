<script setup lang="ts">
// « Je voudrais cette tenue » : elle n'est pas dans la boutique, le client la demande. La photo ne
// part qu'avec son accord ; l'équipe la retrouve dans la gestion, puis elle est effacée.
const props = defineProps<{ photos: Blob[], proposition: string }>()
const { appeler } = useApiBoutique()
const { utilisateur } = useSession()
const id = useId()
const formulaire = reactive({ nom: '', telephone: '', message: props.proposition })
const joindre = ref(false)
const envoi = ref(false)
const envoyee = ref(false)
const erreur = ref('')
// La proposition suit les pièces cherchées, tant que le client n'a pas écrit son propre message.
watch(() => props.proposition, (nouvelle, ancienne) => { if (formulaire.message === ancienne) formulaire.message = nouvelle })
// Une autre photo : l'accord donné valait pour la précédente.
watch(() => props.photos, () => { joindre.value = false; envoyee.value = false })
onMounted(() => {
  formulaire.nom ||= utilisateur.value?.nom ?? ''
  formulaire.telephone ||= utilisateur.value?.telephone ?? ''
})

async function envoyer() {
  erreur.value = ''
  envoi.value = true
  try {
    const corps = new FormData()
    corps.append('nom', formulaire.nom)
    corps.append('telephone', formulaire.telephone)
    corps.append('message', formulaire.message)
    if (joindre.value && props.photos.length) {
      const photo = await assembler(props.photos)
      corps.append('fichier', await reduireImage(new File([photo], 'tenue.jpg', { type: photo.type })), 'tenue.jpg')
    }
    await appeler('/api/v1/contact/tenue', { method: 'POST', body: corps })
    envoyee.value = true
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    envoi.value = false
  }
}
</script>

<template>
  <div v-if="envoyee" class="carte demande" role="status">
    <h2>Demande bien reçue</h2>
    <p>Merci {{ formulaire.nom.split(' ')[0] }}. Nous regardons si nous pouvons faire cette tenue et vous rappelons avec un prix et un délai. Vous ne payez rien avant d'avoir dit oui.</p>
  </div>
  <form v-else class="carte demande" @submit.prevent="envoyer">
    <h2>Commander cette tenue</h2>
    <p class="aide">Elle n'est pas en boutique, ou pas dans cette couleur ? Demandez-la : nous vous rappelons avec un prix et un délai.</p>
    <div class="champ">
      <label :for="`${id}-nom`">Nom</label>
      <input :id="`${id}-nom`" v-model="formulaire.nom" autocomplete="name" minlength="2" maxlength="120" required>
    </div>
    <div class="champ">
      <label :for="`${id}-telephone`">Téléphone (pour vous répondre)</label>
      <input :id="`${id}-telephone`" v-model="formulaire.telephone" type="tel" inputmode="tel" autocomplete="tel" placeholder="76 00 00 00" required>
    </div>
    <div class="champ">
      <label :for="`${id}-message`">Ce que vous voulez (taille, quantité, broderie…)</label>
      <textarea :id="`${id}-message`" v-model="formulaire.message" rows="4" minlength="5" maxlength="1000" required />
    </div>
    <label v-if="photos.length" class="accord">
      <input v-model="joindre" type="checkbox">
      <span>Envoyer aussi ma photo à Bibou. C'est moi, ou la personne est adulte et d'accord. Seule l'équipe la voit ; elle est effacée 30 jours après la réponse, et au plus tard au bout de six mois.</span>
    </label>
    <p v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</p>
    <button type="submit" class="bouton" :disabled="envoi">{{ envoi ? 'Envoi…' : 'Demander cette tenue' }}</button>
  </form>
</template>

<style scoped>
.demande { padding: 18px; display: grid; gap: 10px; justify-items: start; }
.demande h2, .demande p { margin: 0; }
.demande h2 { font-size: 1.15rem; }
.demande .champ { width: 100%; margin: 0; }
.demande textarea { width: 100%; }
.accord { display: flex; gap: 10px; align-items: flex-start; font-size: 0.9rem; cursor: pointer; }
.accord input { flex: none; width: 22px; height: 22px; margin: 1px 0 0; accent-color: var(--primaire); }
</style>
