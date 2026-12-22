<script setup lang="ts">
// Une tenue dessinée (groupe SVG) : lumière à gauche, pan d'ombre à droite, prénom brodé.
import type { Forme } from '~/utils/vetements'

const props = defineProps<{ forme: Forme, hex: string, prenom?: string }>()
const t = computed(() => teintes(props.hex))
</script>

<template>
  <g stroke-linecap="round" stroke-linejoin="round">
    <template v-if="forme === 'tunique'">
      <path d="M40 17Q50 14 60 17L50 35Z" :fill="t.col" />
      <path :d="CONTOURS.tunique" :fill="t.base" />
      <path d="M60 17L73 21L89 43L78 52L71 45L72 104Q64 106 57 106Q64 70 60 17Z" :fill="t.ombre" />
      <path d="M27 21L11 43L15 46L30 27Z" :fill="t.clair" />
      <path d="M40 17L50 35L60 17" :stroke="t.clair" stroke-width="2.2" fill="none" />
      <path :d="`${CONTOURS.tunique}M14 40.5L24.5 49M86 40.5L75.5 49M58 56h11v11q-5.5 2-11 0ZM34 80h12v14h-12ZM38 60Q40 82 37 105`" :stroke="t.trait" stroke-width=".7" fill="none" />
      <text v-if="prenom" x="63.5" y="52.6" text-anchor="middle" font-size="4.6" class="brode" :fill="t.fil">{{ prenom }}</text>
    </template>
    <template v-else>
      <path :d="CONTOURS.blouse" :fill="t.base" />
      <path d="M41 14Q50 11 59 14L50 48Z" :fill="t.col" />
      <path d="M59 14L74 19L87 70L76 73L69 38L73 117L60 117Q66 70 59 14Z" :fill="t.ombre" />
      <path d="M41 14L26 19L13 70L24 73L31 38L27 117L73 117L69 38L76 73L87 70L74 19L59 14Q50 11 41 14" :stroke="t.trait" stroke-width=".7" fill="none" />
      <path d="M41 14L34 23L42 28L40 33L50 48L60 33L58 28L66 23L59 14L50 48Z" :fill="t.base" :stroke="t.trait" stroke-width=".7" />
      <path d="M50 48V117M31 84h13v14h-13ZM56 84h13v14h-13ZM31 87.5h13M56 87.5h13M14.5 66L25 69M85.5 66L75 69M37 60Q38 74 35 82" :stroke="t.trait" stroke-width=".7" fill="none" />
      <path d="M53 58v.1M53 72v.1M53 86v.1M53 101v.1" :stroke="t.trait" stroke-width="2" />
      <text v-if="prenom" x="60.5" y="54" text-anchor="middle" font-size="3.7" class="brode" :fill="t.fil">{{ prenom }}</text>
    </template>
  </g>
</template>

<style scoped>
.brode { font-family: var(--police-titres); font-weight: 600; }
</style>
