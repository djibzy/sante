<script setup lang="ts">
// « Rappeler » : par le bot Telegram si la personne y est reliée ; sinon un message WhatsApp déjà
// écrit, que la direction envoie elle-même.
const props = defineProps<{ compte: string | null, objet: string, texte: string }>()
const { espace, rappeler } = useGestion()
const { attente, erreur, agir } = useAction()
const envoye = ref('')
const whatsapp = ref('')
const dernier = computed(() => envoye.value || espace.value?.rappels[props.objet])

const envoyer = () => agir(async () => {
  const fait = await rappeler(props.compte!, props.objet, props.texte)
  if (fait.telegram) envoye.value = fait.le
  else whatsapp.value = `https://wa.me/${fait.telephone.replace(/\D/g, '')}?text=${encodeURIComponent(props.texte)}`
})
</script>

<template>
  <div v-if="compte" class="rappel">
    <a v-if="whatsapp" class="bouton bouton-secondaire" :href="whatsapp" target="_blank" rel="noopener">Envoyer par WhatsApp</a>
    <button v-else type="button" class="bouton bouton-secondaire" :disabled="attente" @click="envoyer">Rappeler</button>
    <span class="aide" role="status">
      <template v-if="erreur">{{ erreur }}</template>
      <template v-else-if="whatsapp">Pas encore relié à Telegram : le message est prêt.</template>
      <template v-else-if="dernier">Rappel envoyé, {{ formaterDateHeure(dernier) }}</template>
    </span>
  </div>
</template>

<style scoped>
.rappel { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 12px; }
.rappel .bouton { min-height: 44px; }
</style>
