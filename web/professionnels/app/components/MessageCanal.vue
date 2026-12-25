<script setup lang="ts">
import type { Message } from '~/types/professionnels'

// Un message du canal, question ou réponse, et ses gestes : répondre, puis retirer ou signaler.
const props = defineProps<{ message: Message, equipe?: boolean, envoi: boolean }>()
const emit = defineEmits<{ repondre: [], retirer: [], signaler: [] }>()
const question = ref(false)
const retirable = computed(() => props.equipe || props.message.le_mien)
function confirmer() {
  question.value = false
  if (retirable.value) emit('retirer')
  else emit('signaler')
}
</script>

<template>
  <div>
    <p class="aide"><strong>{{ message.auteur }}</strong><template v-if="message.metier"> · {{ nomMetier(message.metier) }}</template> · {{ formaterDateHeure(message.cree_le) }}</p>
    <p v-if="message.retire" class="aide">Message retiré.</p>
    <template v-else>
      <p class="texte-libre">{{ message.texte }}</p>
      <div v-if="question" class="boutons" role="alert">
        {{ retirable ? 'Retirer ce message pour tous ?' : 'Signaler ce message aux modérateurs ?' }}
        <button type="button" class="bouton" :disabled="envoi" @click="confirmer">Oui</button>
        <button type="button" class="bouton bouton-discret" @click="question = false">Annuler</button>
      </div>
      <div v-else class="boutons gestes">
        <button type="button" class="bouton bouton-discret" @click="emit('repondre')">Répondre</button>
        <button type="button" class="bouton bouton-discret" @click="question = true">{{ retirable ? 'Retirer' : 'Signaler' }}</button>
      </div>
    </template>
  </div>
</template>

<style scoped>
p { margin: 0 0 6px; }
.gestes { margin-left: -0.6em; }
.gestes .bouton { min-height: 36px; font-size: 0.9rem; }
</style>
