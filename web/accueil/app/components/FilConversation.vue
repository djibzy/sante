<script setup lang="ts">
// Les messages d'une conversation, du plus ancien au plus récent. « equipe » : vu par l'équipe, qui
// peut effacer un texte parlant de santé.
defineProps<{ messages: MessageConversation[], equipe?: boolean, attente?: boolean }>()
const emit = defineEmits<{ effacer: [id: string] }>()
const question = ref('')
</script>

<template>
  <ol class="fil" aria-label="Messages">
    <li v-for="m in messages" :key="m.id" :class="{ equipe: m.equipe }">
      <p class="qui"><strong>{{ equipe ? m.auteur : m.equipe ? 'L\'équipe' : 'Vous' }}</strong> · {{ quandMessage(m.cree_le) }}</p>
      <p v-if="m.efface">Message effacé par l'équipe.</p>
      <p v-else class="texte">{{ m.texte }}</p>
      <template v-if="equipe && !m.efface">
        <p v-if="question === m.id" role="alert">
          Effacer ce texte pour toujours ?
          <button type="button" class="lien" :disabled="attente" @click="emit('effacer', m.id); question = ''">Oui, effacer</button>
          <button type="button" class="lien" @click="question = ''">Annuler</button>
        </p>
        <button v-else type="button" class="lien" @click="question = m.id">Effacer : il parle de santé</button>
      </template>
    </li>
  </ol>
</template>

<style scoped>
.fil { display: grid; gap: 10px; margin: 0; padding: 0; list-style: none; }
.fil li { max-width: 92%; padding: 12px 16px; border-radius: var(--rayon); background: var(--sable); }
.fil li.equipe { justify-self: end; background: var(--primaire-clair); }
.fil p { margin: 0; }
.qui { font-size: 0.9rem; }
.texte { white-space: pre-line; overflow-wrap: anywhere; }
.lien { min-height: 44px; padding: 0 8px 0 0; border: 0; background: none; color: var(--primaire-fonce); font: inherit; font-size: 0.92rem; text-decoration: underline; cursor: pointer; }
</style>
