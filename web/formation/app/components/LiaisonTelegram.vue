<script setup lang="ts">
import type { GroupeTelegram } from '~/types/formation'

// Le groupe Telegram d'une promotion, ou l'entrée de la communauté (promotion vide) : le relier au
// bot, voir ce que le bot peut y faire, créer le lien d'entrée, publier l'invitation.
const props = defineProps<{ groupe: GroupeTelegram | null, promotion: string | null, lien?: string }>()
const emit = defineEmits<{ change: [] }>()
const { appeler } = useApiFormation()
interface Etat { joignable: boolean, administrateur: boolean, manquants: string[], membres: number | null }
const etat = ref<Etat | null>(null)
const liaison = ref<{ lien: string, commande: string, minutes: number } | null>(null)
const erreur = ref('')
const message = ref('')
const envoi = ref(false)
const aDelier = ref(false)
// À l'entrée de la communauté, le bot n'a qu'à épingler ses annonces : aucun pouvoir sur les membres.
const manquants = computed(() => etat.value?.manquants.filter(m => props.promotion || m === 'épingler les messages') ?? [])
const pret = computed(() => etat.value?.joignable && etat.value.administrateur && !manquants.value.length)

async function agir(action: () => Promise<string>) {
  erreur.value = message.value = ''
  envoi.value = true
  try {
    message.value = await action()
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    envoi.value = false
  }
}
async function verifier() {
  etat.value = null
  if (props.groupe) etat.value = await appeler<Etat>(`/api/v1/equipe/groupes/${props.groupe.id}/etat`)
}
watch(() => props.groupe?.id, () => agir(async () => { await verifier(); return '' }), { immediate: true })

const relier = () => agir(async () => {
  liaison.value = await appeler('/api/v1/equipe/groupes/liaison', { method: 'POST', body: { promotion_id: props.promotion } })
  return ''
})
const creerLien = () => agir(async () => {
  await appeler(`/api/v1/equipe/groupes/${props.groupe!.id}/lien`, { method: 'POST' })
  emit('change')
  return 'Le lien d\'entrée est créé. Les étudiants acceptés le voient dans leur espace.'
})
const inviter = () => agir(async () => {
  await appeler(`/api/v1/equipe/groupes/${props.groupe!.id}/invitation`, { method: 'POST' })
  return 'L\'invitation est publiée dans le groupe.'
})
const delier = () => agir(async () => {
  await appeler(`/api/v1/equipe/groupes/${props.groupe!.id}`, { method: 'DELETE' })
  aDelier.value = false
  liaison.value = null
  emit('change')
  return 'Le bot ne tient plus ce groupe.'
})
</script>

<template>
  <div class="liaison">
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>
    <template v-if="groupe">
      <p>Groupe Telegram relié : <strong>{{ groupe.titre }}</strong><template v-if="etat?.membres"> · {{ compter(etat.membres, 'membre') }}</template></p>
      <p v-if="etat && !etat.joignable" class="alerte alerte-erreur" role="alert">Le bot ne voit plus ce groupe. Vérifiez qu'il y est encore, ou reliez-le de nouveau.</p>
      <p v-else-if="etat && !pret" class="alerte alerte-info">
        Dans le groupe, faites du bot un administrateur et accordez-lui : {{ manquants.join(', ') || 'le rôle d\'administrateur' }}.
        <button type="button" class="bouton bouton-discret" :disabled="envoi" @click="agir(async () => { await verifier(); return '' })">Vérifier de nouveau</button>
      </p>
      <p v-else-if="pret" class="aide">Le bot a tous les droits qu'il lui faut.</p>
      <div v-if="aDelier" role="alert">
        <p>Le bot n'annoncera plus rien et ne conduira plus de séance dans ce groupe. Continuer ?</p>
        <div class="boutons">
          <button type="button" class="bouton" :disabled="envoi" @click="delier">Oui, le délier</button>
          <button type="button" class="bouton bouton-discret" @click="aDelier = false">Annuler</button>
        </div>
      </div>
      <div v-else class="boutons">
        <button v-if="promotion && !lien" type="button" class="bouton" :disabled="envoi" @click="creerLien">Créer le lien d'entrée</button>
        <button v-if="!promotion" type="button" class="bouton bouton-secondaire" :disabled="envoi || !etat?.joignable" @click="inviter">Publier l'invitation</button>
        <button v-if="promotion && lien" type="button" class="bouton bouton-discret" :disabled="envoi" @click="creerLien">Changer le lien d'entrée</button>
        <button type="button" class="bouton bouton-discret danger" @click="aDelier = true">Délier</button>
      </div>
    </template>
    <template v-else-if="liaison">
      <ol>
        <li v-if="promotion">Dans Telegram, créez d'abord le groupe, sans personne d'autre que l'équipe.</li>
        <li><a :href="liaison.lien" target="_blank" rel="noopener" class="bouton">Ajouter le bot au groupe</a> Choisissez le groupe et gardez les droits proposés.</li>
        <li>Le bot y écrit un message : c'est relié. S'il n'écrit rien, envoyez dans le groupe : <code>{{ liaison.commande }}</code></li>
        <li v-if="!promotion">Votre groupe a des sujets ? Ouvrez le sujet des annonces et envoyez-y : <code>{{ liaison.commande }}</code> Le bot n'écrira que là.</li>
      </ol>
      <p class="aide">Ce lien vaut {{ liaison.minutes }} minutes. Ne le partagez pas.</p>
      <button type="button" class="bouton bouton-secondaire" @click="emit('change')">C'est fait</button>
    </template>
    <button v-else type="button" class="bouton" :disabled="envoi" @click="relier">{{ promotion ? 'Relier le groupe Telegram' : 'Relier un groupe d\'entrée' }}</button>
  </div>
</template>

<style scoped>
.liaison p { margin: 4px 0 10px; }
ol { padding-left: 1.3em; display: grid; gap: 10px; }
code { user-select: all; overflow-wrap: anywhere; padding: 2px 6px; border-radius: 6px; background: var(--sable); }
</style>
