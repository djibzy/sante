<script setup lang="ts">
import type { LienSecret } from '~/types/prestations'

// Un lien secret qui vient d'être créé : ce qui est vraiment parti, et de quoi l'envoyer soi-même.
defineProps<{ lien: LienSecret; libelle: string }>()
</script>

<template>
  <div class="pile" role="status">
    <p>{{ lien.sms_envoye ? 'SMS envoyé.' : 'Aucun SMS n\'est parti : envoyez ce lien par WhatsApp, ou copiez-le.' }}</p>
    <div class="boutons">
      <a :href="lien.whatsapp" class="bouton" :class="{ 'bouton-secondaire': lien.sms_envoye }" target="_blank" rel="noopener">Envoyer par WhatsApp</a>
    </div>
    <input class="lien-copiable" :value="lien.lien" readonly :aria-label="libelle" @focus="($event.target as HTMLInputElement).select()">
  </div>
</template>
