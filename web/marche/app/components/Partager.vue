<script setup lang="ts">
// Envoyer l'adresse de la page par WhatsApp : la personne choisit à qui. Rien ne part d'ici.
const props = defineProps<{ texte: string }>()
const lien = ref(lienWhatsApp(props.texte))
onMounted(() => { lien.value = lienWhatsApp(`${props.texte}\n${window.location.origin}${window.location.pathname}`) })
</script>

<template>
  <a :href="lien" target="_blank" rel="noopener" class="bouton bouton-secondaire"><Picto nom="partager" /> Partager sur WhatsApp</a>
</template>
