<script setup lang="ts">
// Le haut d'une blouse ou d'une tunique, vu de près, avec le nom et la fonction brodés côté cœur.
// La taille des lettres suit la longueur du texte : un nom long reste sur le vêtement.
const props = defineProps<{ forme: 'blouse' | 'tunique', hex: string, nom: string, fonction: string }>()

const TUNIQUE = 'M40 17L27 21L11 43L22 52L29 45L28 104Q50 108 72 104L71 45L78 52L89 43L73 21L60 17L50 35Z'
const claire = computed(() => estClaire(props.hex))
const t = computed(() => {
  const base = props.hex
  const encre = '#0b0a1f'
  const blanche = luminance(base) > 0.9
  return {
    base,
    ombre: blanche ? '#dcd9ea' : melanger(base, encre, 0.2),
    trait: blanche ? '#a3a0bd' : melanger(base, encre, 0.42),
    clair: blanche ? '#ffffff' : melanger(base, '#ffffff', 0.22),
    col: blanche ? '#c9cde0' : melanger(base, encre, 0.4),
    // Le fil le plus lisible sur ce tissu : bleu Bibou, encre ou blanc.
    fil: claire.value ? '#1000d0' : luminance(base) > 0.22 ? '#1d1a17' : '#ffffff',
  }
})
const taille = (texte: string, max: number, place: number) => Math.min(max, place / (0.55 * Math.max(texte.length, 1))).toFixed(2)
const place = computed(() => (props.forme === 'tunique' ? { x: 61.5, y: 46 } : { x: 60.4, y: 50 }))
const libelle = computed(() => `${props.forme === 'tunique' ? 'Tunique' : 'Blouse'} brodée : ${[props.nom, props.fonction].filter(Boolean).join(', ')}`)
</script>

<template>
  <svg viewBox="25 12 56 56" preserveAspectRatio="xMidYMid slice" role="img" :aria-label="libelle" class="en-grand">
    <g stroke-linecap="round" stroke-linejoin="round" stroke-width=".4">
      <template v-if="forme === 'tunique'">
        <path d="M40 17Q50 14 60 17L50 35Z" :fill="t.col" />
        <path :d="TUNIQUE" :fill="t.base" />
        <path d="M60 17L73 21L89 43L78 52L71 45L72 104Q64 106 57 106Q64 70 60 17Z" :fill="t.ombre" />
        <path d="M27 21L11 43L15 46L30 27Z" :fill="t.clair" />
        <path d="M40 17L50 35L60 17" :stroke="t.clair" stroke-width="2.2" fill="none" />
        <path :d="`${TUNIQUE}M14 40.5L24.5 49M86 40.5L75.5 49M57 56h12v12q-6 2-12 0ZM38 60Q40 82 37 105M29 45Q32 40 31 33M71 45Q68 40 69 33`" :stroke="t.trait" fill="none" />
      </template>
      <template v-else>
        <path d="M41 14L26 19L13 70L24 73L31 38L27 117L73 117L69 38L76 73L87 70L74 19L59 14Z" :fill="t.base" />
        <path d="M41 14Q50 11 59 14L50 48Z" :fill="t.col" />
        <path d="M59 14L74 19L87 70L76 73L69 38L73 117L60 117Q66 70 59 14Z" :fill="t.ombre" />
        <path d="M41 14L26 19L13 70L24 73L31 38L27 117L73 117L69 38L76 73L87 70L74 19L59 14Q50 11 41 14" :stroke="t.trait" fill="none" />
        <path d="M41 14L34 23L42 28L40 33L50 48L60 33L58 28L66 23L59 14L50 48Z" :fill="t.base" :stroke="t.trait" />
        <path d="M50 48V117M37 60Q38 74 35 82M31 38Q34 34 33 28M69 38Q66 34 67 28" :stroke="t.trait" fill="none" />
        <path d="M53 58v.1M53 72v.1" :stroke="t.trait" stroke-width="2" />
      </template>
    </g>
    <text :x="place.x" :y="place.y" text-anchor="middle" :font-size="taille(nom, 3, 15.5)" class="nom" :fill="t.fil">{{ nom }}</text>
    <text :x="place.x" :y="place.y + 2.6" text-anchor="middle" :font-size="taille(fonction, 1.6, 14)" :fill="t.fil">{{ fonction }}</text>
  </svg>
</template>

<style scoped>
.en-grand { display: block; width: 100%; height: 100%; }
.nom { font-family: var(--police-titres); font-weight: 600; }
</style>
