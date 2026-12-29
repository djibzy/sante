<script setup lang="ts">
import type { MessageGroupe } from '~/types/professionnels'

// Un message de groupe anonyme et ses gestes. Signaler demande une raison : « patient » cache
// le message aussitôt.
const props = defineProps<{ message: MessageGroupe, equipe?: boolean, envoi: boolean, ferme?: boolean }>()
const emit = defineEmits<{ repondre: [], retirer: [], signaler: [motif: string], exclure: [] }>()
const question = ref(false)
const motif = ref('')
const retirable = computed(() => props.equipe || props.message.le_mien)
const auteur = computed(() => {
  const m = props.message
  if (m.equipe) return 'Équipe Yasal Santé'
  return (m.rang === 1 ? 'Membre 1, qui pose la question' : `Membre ${m.rang}`) + (m.le_mien ? ' (vous)' : '')
})
function confirmer() {
  question.value = false
  if (retirable.value) emit('retirer')
  else emit('signaler', motif.value)
}
</script>

<template>
  <div>
    <p class="aide"><strong>{{ auteur }}</strong><template v-if="message.metier"> · {{ nomMetier(message.metier) }}</template> · {{ formaterDateHeure(message.cree_le) }}</p>
    <p v-if="message.retire" class="aide">Message retiré.</p>
    <p v-else-if="message.masque && !message.texte" class="aide">Message caché en attendant la lecture d'un modérateur.</p>
    <template v-else>
      <p v-if="message.masque" class="aide"><strong>Caché aux autres membres</strong> en attendant un modérateur.</p>
      <p class="texte-libre">{{ message.texte }}</p>
      <form v-if="question" class="boutons" @submit.prevent="confirmer">
        <span v-if="retirable">Retirer ce message pour tous ?</span>
        <template v-else>
          <label :for="`motif-${message.id}`">Pourquoi le signaler ?</label>
          <select :id="`motif-${message.id}`" v-model="motif" required>
            <option value="" disabled>Choisir</option>
            <option v-for="(nom, cle) in MOTIFS_SIGNALEMENT" :key="cle" :value="cle">{{ nom }}</option>
          </select>
        </template>
        <button type="submit" class="bouton" :disabled="envoi">{{ retirable ? 'Oui, retirer' : 'Envoyer aux modérateurs' }}</button>
        <button type="button" class="bouton bouton-discret" @click="question = false">Annuler</button>
      </form>
      <div v-else class="boutons gestes">
        <button v-if="!ferme" type="button" class="bouton bouton-discret" @click="emit('repondre')">Répondre</button>
        <button type="button" class="bouton bouton-discret" @click="question = true">{{ retirable ? 'Retirer' : 'Signaler' }}</button>
        <button v-if="equipe && !message.equipe" type="button" class="bouton bouton-discret" @click="emit('exclure')">Exclure l'auteur</button>
      </div>
    </template>
  </div>
</template>

<style scoped>
p { margin: 0 0 6px; }
.gestes { margin-left: -0.6em; }
.gestes .bouton { min-height: 36px; font-size: 0.9rem; }
select { max-width: 100%; }
</style>
