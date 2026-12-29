<script setup lang="ts">
import type { Corpulence, Sexe, Zone } from '~/utils/symptomes-contenu'

// Le corps, de face et de dos : on touche l'endroit qui fait mal. Images générées par IA pour Bibou
// (aucune personne réelle), habillées, déclinées par corpulence (outils/corps.py). Les boutons posés à côté disent la même chose à qui n'utilise
// pas le dessin : lecteur d'écran, clavier, petit écran.
const props = defineProps<{ sexe: Sexe, corpulence: Corpulence, intime: boolean }>()
const emit = defineEmits<{ choisir: [zone: Zone] }>()
const dos = ref(false)
const survol = ref<Zone | ''>('')

// Contours sur une image de 600 × 1200 ; le côté droit est le miroir du gauche.
const miroir = (points: string) => points.split(' ').map((p) => {
  const [x, y] = p.split(',')
  return `${600 - Number(x)},${y}`
}).join(' ')
const BRAS: Record<Sexe, string> = {
  femme: '172,244 214,262 208,380 194,480 160,712 106,706 116,590 146,350',
  homme: '160,238 206,262 206,380 186,520 176,712 118,704 122,500 140,330',
}
const JAMBE: Record<Sexe, string> = {
  femme: '192,560 232,575 296,655 262,860 250,1060 246,1140 166,1144 190,1060 188,850',
  homme: '194,570 232,582 296,665 262,870 246,1060 236,1140 150,1140 184,1050 188,850',
}
const formes = computed(() => {
  const s = props.sexe
  const bas = s === 'femme' ? 552 : 564
  const liste: { zone: Zone, points: string[] }[] = [
    { zone: 'tete', points: ['246,70 270,48 330,48 354,70 358,140 340,196 300,212 260,196 242,140'] },
    { zone: 'cou', points: ['262,200 300,216 338,200 346,232 300,250 254,232'] },
    ...(dos.value
      ? [{ zone: 'dos' as Zone, points: [`218,248 300,254 382,248 394,400 398,${bas} 202,${bas} 206,400`] }]
      : [
          { zone: 'poitrine' as Zone, points: ['218,248 300,254 382,248 392,390 208,390'] },
          { zone: 'ventre' as Zone, points: [`208,394 392,394 398,${bas} 202,${bas}`] },
        ]),
    { zone: 'bras', points: [BRAS[s], miroir(BRAS[s])] },
    { zone: 'jambes', points: [JAMBE[s], miroir(JAMBE[s])] },
    // En dernier : elle passe au-dessus du haut des jambes.
    ...(props.intime ? [{ zone: 'intime' as Zone, points: [`236,${bas + 6} 364,${bas + 6} 304,${bas + 98} 296,${bas + 98}`] }] : []),
  ]
  // Un point tous les 30 pixels environ : les contours épousent le corps choisi.
  return liste.map(f => ({ zone: f.zone, points: f.points.map(suivre) }))
})
function suivre(contour: string) {
  const sommets = contour.split(' ').map(p => p.split(',').map(Number) as [number, number])
  return sommets.flatMap(([x, y], i) => {
    const [x2, y2] = sommets[(i + 1) % sommets.length]!
    const n = Math.max(1, Math.round(Math.hypot(x2 - x, y2 - y) / 30))
    return Array.from({ length: n }, (_, k) => {
      const [px, py] = [x + (x2 - x) * k / n, y + (y2 - y) * k / n]
      return `${suivreCorps(px, py, props.corpulence)},${Math.round(py)}`
    })
  }).join(' ')
}
const image = computed(() => `/corps/${props.sexe}${dos.value ? '-dos' : ''}${props.corpulence === 'moyenne' ? '' : `-${props.corpulence}`}.webp`)
</script>

<template>
  <div class="corps">
    <div class="cotes" role="group" aria-label="Côté du corps">
      <button type="button" :aria-pressed="!dos" @click="dos = false">De face</button>
      <button type="button" :aria-pressed="dos" @click="dos = true">De dos</button>
    </div>
    <div class="image">
      <img :src="image" alt="" width="600" height="1200">
      <svg viewBox="0 0 600 1200" aria-hidden="true">
        <g
          v-for="f in formes" :key="f.zone" :data-zone="f.zone" :class="{ vise: survol === f.zone }"
          @click="emit('choisir', f.zone)" @pointerenter="survol = f.zone" @pointerleave="survol = ''"
        >
          <polygon v-for="p in f.points" :key="p" :points="p" />
        </g>
      </svg>
    </div>
  </div>
</template>

<style scoped>
.corps { display: grid; gap: 12px; justify-items: center; }
.cotes { display: flex; gap: 6px; }
.cotes button { min-height: 44px; padding: 0 18px; border: 1.5px solid #d8ccb8; border-radius: 999px; background: #fff; color: var(--texte); font: inherit; font-weight: 650; cursor: pointer; }
.cotes [aria-pressed='true'] { background: var(--banco); border-color: var(--banco); color: #fff; }
.image { position: relative; width: min(100%, 320px); overflow: hidden; border-radius: 18px; }
.image img { display: block; width: 100%; height: auto; }
svg { position: absolute; inset: 0; width: 100%; height: 100%; }
g { cursor: pointer; }
polygon { fill: rgba(255, 255, 255, 0.07); stroke: rgba(255, 255, 255, 0.7); stroke-width: 3; stroke-linejoin: round; transition: fill var(--duree); }
.vise polygon, g:active polygon { fill: rgba(248, 152, 0, 0.55); stroke: var(--orange); }
</style>
