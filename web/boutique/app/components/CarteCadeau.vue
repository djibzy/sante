<script setup lang="ts">
import type { CleCarte } from '~/utils/cadeaux'

// La carte telle qu'elle est imprimée : le dessin et son titre ; avec `verso`, le message.
const props = defineProps<{ carte: CleCarte, verso?: boolean, destinataire?: string, message?: string, signature?: string }>()
const titre = computed(() => CARTES.find(c => c.cle === props.carte)?.titre ?? 'Merci')
</script>

<template>
  <div class="carte-cadeau" :class="{ verso }">
    <template v-if="verso">
      <p>Pour {{ imprimable(destinataire ?? '').trim() || '…' }}</p>
      <p class="message">{{ imprimable(message ?? '').trim() || 'Votre message s\'écrit ici.' }}</p>
      <p class="signature">{{ imprimable(signature ?? '').trim() }}</p>
    </template>
    <template v-else>
      <img :src="`/cartes/${carte}.svg`" alt="" width="148" height="105">
      <span class="titre-carte" :class="{ long: titre.length > 12 }">{{ titre }}</span>
    </template>
  </div>
</template>

<style scoped>
.carte-cadeau {
  container-type: inline-size; position: relative; aspect-ratio: 148 / 105; overflow: hidden; border-radius: 10px;
  background: #fff; color: #1d1a17; box-shadow: 0 1px 2px rgb(29 26 23 / 12%), 0 10px 26px rgb(29 26 23 / 12%);
}
.carte-cadeau img { display: block; width: 100%; height: 100%; }
.titre-carte { position: absolute; inset: 0; display: grid; place-items: center; font-family: var(--police-titres); font-weight: 600; font-size: 8.1cqw; }
.titre-carte.long { font-size: 5.7cqw; }
/* Au format de la carte, plus haute si le message est long. */
.carte-cadeau.verso { overflow: visible; padding: 22px 24px; display: flex; flex-direction: column; gap: 10px; }
.verso p { margin: 0; overflow-wrap: anywhere; }
.verso .message { white-space: pre-line; }
.verso .signature { text-align: right; }
</style>
