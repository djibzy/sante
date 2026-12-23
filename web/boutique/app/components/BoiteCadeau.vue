<script setup lang="ts">
// Une boîte ouverte d'où dépassent les articles offerts, dessinés dans leur couleur.
export interface ObjetOffert { forme: string, hex: string, couleur?: string | null }
const props = defineProps<{ objets: ObjetOffert[], libelle?: string }>()
// Places dans la boîte, de gauche à droite : plus il y a d'objets, plus ils sont petits.
const places = computed(() => {
  const n = props.objets.length
  const echelle = [1.15, 1.15, 1.08, 0.94, 0.82][Math.min(n, 4)]!
  const pas = 208 / n
  return props.objets.map((o, i) => {
    const x = 46 + pas * (i + 0.5) - 50 * echelle
    const y = 148 - 104 * echelle - (i % 2 ? 0 : 12)
    const angle = n === 1 ? 0 : (i - (n - 1) / 2) * 7
    return { ...o, transform: `translate(${x} ${y}) rotate(${angle} ${50 * echelle} ${110 * echelle}) scale(${echelle})` }
  })
})
</script>

<template>
  <svg viewBox="0 30 300 210" class="boite" :role="libelle ? 'img' : undefined" :aria-label="libelle" :aria-hidden="libelle ? undefined : 'true'">
    <path d="M38 142h224l14-16H24Z" fill="#0b0096" />
    <TraceVetement v-for="(o, i) in places" :key="i" :forme="o.forme" :hex="o.hex" :couleur="o.couleur" :transform="o.transform" />
    <path d="M38 142h224v78q0 10-10 10H48q-10 0-10-10Z" fill="#1000d0" />
    <path d="M38 142h224v12H38Z" fill="#0b0096" opacity=".45" />
    <path d="M136 142h28v88h-28Z" fill="#f89800" />
    <path d="M150 178C126 150 98 160 104 176C109 190 134 188 150 180C166 188 191 190 196 176C202 160 174 150 150 178Z" fill="#ffc861" />
    <path d="M150 180l-20 32l10-1l5 9l5-32l5 32l5-9l10 1Z" fill="#ffc861" />
    <circle cx="150" cy="179" r="8" fill="#f89800" />
  </svg>
</template>

<style scoped>
.boite { display: block; width: 100%; height: auto; }
</style>
