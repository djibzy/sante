<script setup lang="ts">
import type { IdentiteCampagne } from '~/types/campagnes'

// Le logo d'une campagne ; sans logo, ses initiales sur sa couleur.
const props = withDefaults(defineProps<{
  reference: string
  nom: string
  identite?: IdentiteCampagne | null
  taille?: number
  /** Change quand le logo change : l'image est relue. */
  version?: string | number
}>(), { identite: null, taille: 48, version: '' })

const { logo } = useLogos()
const adresse = ref('')
const initiales = computed(() => props.nom.split(/\s+/).filter(m => m.length > 2 || /^[A-Z]/.test(m))
  .slice(0, 2).map(m => m[0]!.toUpperCase()).join('') || props.nom.slice(0, 2).toUpperCase())
const couleur = computed(() => props.identite?.couleur || 'var(--primaire)')

async function charger() {
  adresse.value = props.identite?.logo ? await logo(props.reference, String(props.version)) : ''
}
onMounted(charger)
watch(() => [props.reference, props.identite?.logo, props.version], charger)
</script>

<template>
  <img
    v-if="adresse" :src="adresse" :alt="`Logo de ${nom}`" class="logo-campagne"
    :style="{ width: `${taille}px`, height: `${taille}px` }"
  >
  <span
    v-else class="logo-campagne initiales" aria-hidden="true"
    :style="{ width: `${taille}px`, height: `${taille}px`, background: couleur, fontSize: `${Math.round(taille * 0.38)}px` }"
  >{{ initiales }}</span>
</template>

<style scoped>
.logo-campagne {
  flex: none;
  border-radius: 12px;
  object-fit: contain;
  background: var(--surface);
}
.initiales {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: #fff;
  font-weight: 700;
  letter-spacing: 0.02em;
}
</style>
