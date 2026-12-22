<script setup lang="ts">
import type { Inscription } from '~/types/formation'

// Où en est l'accès à un pack, et comment payer. Le paiement se fait hors du site : l'équipe le
// note quand elle l'a reçu.
defineProps<{ inscription: Inscription }>()
</script>

<template>
  <div>
    <p v-if="inscription.acces === 'ouvert'" class="alerte alerte-succes" role="status">Votre accès est ouvert jusqu'au {{ formaterDate(inscription.expire_le!) }}.</p>
    <p v-else-if="inscription.statut === 'refusee'" class="alerte alerte-info" role="status">Cet accès a été retiré. Si c'est une erreur, parlez-en à l'équipe.</p>
    <template v-else>
      <p class="alerte alerte-info" role="status">
        {{ inscription.acces === 'expire' ? `Votre accès s'est terminé le ${formaterDate(inscription.expire_le!)}. Vos résultats sont gardés : payez de nouveau pour continuer.` : 'Votre demande est envoyée. Le pack s\'ouvre dès que l\'équipe a reçu votre paiement.' }}
      </p>
      <template v-if="inscription.prix_fcfa">
        <h3>Comment payer {{ formaterFcfa(inscription.prix_fcfa) }}</h3>
        <p class="consigne">{{ inscription.comment_payer }}</p>
      </template>
    </template>
  </div>
</template>

<style scoped>
.consigne { white-space: pre-line; overflow-wrap: anywhere; }
h3 { margin: 0 0 6px; }
</style>
