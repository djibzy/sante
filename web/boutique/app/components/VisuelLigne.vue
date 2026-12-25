<script setup lang="ts">
import type { LignePanier } from '~/composables/usePanier'
import type { LigneChiffree } from '~/types/commandes'

// L'article choisi, dans sa couleur : la photo de l'équipe si elle existe dans cette couleur,
// sinon le vêtement porté ou dessiné, sinon le pictogramme du rayon. Avant la réponse du serveur
// (ou hors ligne), la couleur gardée avec la ligne suffit.
const props = defineProps<{ ligne: LignePanier, chiffree?: LigneChiffree | null }>()
const adresse = useAdresseImage()
const absente = ref(false)
watch(() => props.chiffree?.image, () => { absente.value = false })
const forme = computed(() => formeArticle(props.ligne.rayon_slug, props.ligne.slug))
const couleur = computed(() => props.chiffree?.couleur ?? props.ligne.couleur ?? null)
const hex = computed(() => props.chiffree?.couleur_hex ?? props.ligne.couleur_hex ?? TEINTES_OBJETS[forme.value ?? ''] ?? null)
</script>

<template>
  <NuxtLink :to="`/produits/${ligne.slug}`" class="visuel-ligne" tabindex="-1" aria-hidden="true">
    <img v-if="chiffree?.image && !absente" :src="adresse(chiffree.image)" alt="" width="84" height="105" @error="absente = true">
    <VisuelArticle v-else-if="forme && hex" :forme="forme" :hex="hex" :couleur="couleur" :genre="chiffree?.genre" fond />
    <ChartePictogramme v-else :type="ligne.rayon_slug" :taille="52" />
  </NuxtLink>
</template>

<style scoped>
.visuel-ligne { display: grid; place-items: center; width: 84px; aspect-ratio: 4 / 5; border-radius: 10px; overflow: hidden; background: var(--fond-doux); }
.visuel-ligne img { width: 100%; height: 100%; object-fit: cover; }
</style>
