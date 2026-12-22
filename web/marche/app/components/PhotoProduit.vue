<script setup lang="ts">
// Photo d'un produit ou d'une boutique ; sans photo (ou si elle ne se charge pas), le
// pictogramme de son rayon.
const props = defineProps<{ photo: string, rayon?: string, taillePicto?: number }>()
const adresse = useAdressePhoto()
const perdue = ref(false)
watch(() => props.photo, () => { perdue.value = false })
</script>

<template>
  <span class="photo">
    <img v-if="photo && !perdue" :src="adresse(photo)" alt="" loading="lazy" decoding="async" @error="perdue = true">
    <Picto v-else :nom="(rayon as 'maison') ?? 'boutique'" :taille="taillePicto ?? 56" />
  </span>
</template>

<style scoped>
.photo { display: grid; place-items: center; overflow: hidden; background: #fff; color: var(--primaire); }
.photo:has(svg) { background: var(--primaire-clair); }
.photo img { width: 100%; height: 100%; object-fit: cover; }
</style>
