<script setup lang="ts">
// Un article sans photo de l'équipe : porté par le mannequin photographié quand son vêtement l'est,
// cadré sur lui ; dessiné sinon (T-shirt, montre).
const props = defineProps<{
  forme: string
  hex: string
  couleur?: string | null
  brode?: boolean
  fond?: boolean
  genre?: string | null // article pour femme ou pour homme : sur le bon mannequin ; mixte : au choix du visiteur
  libelle?: string // sans lui, l'image est décorative
}>()
const habits = computed(() => {
  const pieces = piecesDeLArticle(props.forme)
  return pieces && Object.fromEntries(Object.entries(pieces).map(([cle, forme]) => [cle, { forme, hex: props.hex, couleur: props.couleur }]))
})
const modele = computed(() => (props.genre === 'femme' || props.genre === 'homme' ? props.genre : undefined))
</script>

<template>
  <Mannequin v-if="habits" v-bind="habits" :genre="modele" :cadrage="cadrageDeLArticle(forme)" :libelle="libelle" />
  <IllustrationArticle v-else :forme="forme" :hex="hex" :couleur="couleur" :brode="brode" :fond="fond" :libelle="libelle" />
</template>
