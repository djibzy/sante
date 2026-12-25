<script setup lang="ts">
import type { EtatMessage } from '~/types/prestations'

// Le message du bon est-il vraiment parti ? Sinon, il se copie d'un geste dans WhatsApp.
const props = defineProps<{ reference: string }>()
const { appeler } = useApiPrestations()
const message = ref<EtatMessage | null>(null)
const TEXTES: Record<EtatMessage['etat'], string> = {
  aucun: '',
  coupe: 'Les SMS sont coupés pour ce contrat.',
  non_branche: 'Aucun SMS n\'est parti : le compte SMS n\'est pas encore branché.',
  en_attente: 'Le SMS à la structure est en route.',
  envoye: 'SMS envoyé à la structure.',
  echec: 'Le SMS n\'est pas passé.',
}

async function charger() {
  try {
    message.value = await appeler<EtatMessage>(`/api/v1/collectes/${props.reference}/message`)
  } catch {
    message.value = null // un complément : son absence n'empêche rien
  }
}
onMounted(charger)
watch(() => props.reference, charger)
defineExpose({ charger })
</script>

<template>
  <div v-if="message && message.etat !== 'aucun'" class="message-bon">
    <span>{{ TEXTES[message.etat] }}</span>
    <a
      v-if="message.whatsapp && !['envoye', 'en_attente'].includes(message.etat)" :href="message.whatsapp"
      class="bouton bouton-secondaire" target="_blank" rel="noopener"
    >Envoyer par WhatsApp</a>
  </div>
</template>

<style scoped>
.message-bon { display: flex; flex-wrap: wrap; gap: 8px 12px; align-items: center; }
</style>
