<script setup lang="ts">
import type { Inscription } from '~/types/formation'

// Le code d'ami d'un pack : le partager, et ce qu'on y gagne.
const props = defineProps<{ inscription: Inscription }>()
const partage = ref(false)
const copie = ref(false)
const texte = computed(() =>
  `Je prépare mon examen avec « ${props.inscription.promotion.titre} » de Yasal Santé. Avec mon code ${props.inscription.code_parrain}, tu gagnes ${compter(props.inscription.jours_parrainage, 'jour')} de plus.`)
onMounted(() => { partage.value = 'share' in navigator })
const adresse = () => `${location.origin}/packs/${props.inscription.promotion.id}`
async function envoyer() {
  try {
    if (partage.value) await navigator.share({ text: texte.value, url: adresse() })
    else {
      await navigator.clipboard.writeText(`${texte.value} ${adresse()}`)
      copie.value = true
    }
  } catch { /* partage refermé : le code reste à l'écran */ }
}
</script>

<template>
  <div class="parrainage">
    <p><strong>Invitez un ami</strong> : votre code est <strong class="code">{{ inscription.code_parrain }}</strong>. À son premier paiement, vous gagnez chacun {{ compter(inscription.jours_parrainage, 'jour') }}.</p>
    <button type="button" class="bouton bouton-secondaire" @click="envoyer">{{ partage ? 'Partager mon code' : 'Copier l\'invitation' }}</button>
    <span v-if="copie" role="status"> Copié.</span>
  </div>
</template>

<style scoped>
.parrainage { margin: 14px 0; padding: 12px 14px; border: 1.5px dashed var(--or-du-mali); border-radius: 10px; }
.parrainage p { margin: 0 0 10px; }
.code { letter-spacing: 0.1em; user-select: all; white-space: nowrap; }
</style>
