<script setup lang="ts">
// Signer au doigt sur le téléphone de l'agent (facultatif). Un petit PNG, joint au bon.
defineProps<{ libelle: string }>()
const signature = defineModel<string>({ required: true })
const toile = ref<HTMLCanvasElement | null>(null)
const LARGEUR = 480
const HAUTEUR = 160
let trace = false

function point(e: PointerEvent): [number, number] {
  const cadre = toile.value!.getBoundingClientRect()
  return [(e.clientX - cadre.left) * LARGEUR / cadre.width, (e.clientY - cadre.top) * HAUTEUR / cadre.height]
}

function commencer(e: PointerEvent) {
  const dessin = toile.value?.getContext('2d')
  if (!dessin) return
  toile.value!.setPointerCapture(e.pointerId)
  trace = true
  dessin.lineWidth = 3
  dessin.lineCap = dessin.lineJoin = 'round'
  dessin.strokeStyle = '#1d1a17'
  dessin.beginPath()
  dessin.moveTo(...point(e))
}

function tracer(e: PointerEvent) {
  const dessin = toile.value?.getContext('2d')
  if (!trace || !dessin) return
  dessin.lineTo(...point(e))
  dessin.stroke()
}

function finir() {
  if (!trace) return
  trace = false
  signature.value = toile.value!.toDataURL('image/png')
}

function effacer() {
  toile.value?.getContext('2d')?.clearRect(0, 0, LARGEUR, HAUTEUR)
  signature.value = ''
}
</script>

<template>
  <details class="signature">
    <summary>{{ libelle }} <span class="aide">(facultatif)</span></summary>
    <canvas
      ref="toile" :width="LARGEUR" :height="HAUTEUR" role="img" :aria-label="signature ? 'Signature dessinée' : 'Zone où signer au doigt'"
      @pointerdown="commencer" @pointermove="tracer" @pointerup="finir" @pointercancel="finir"
    />
    <button v-if="signature" type="button" class="bouton bouton-discret" @click="effacer">Effacer la signature</button>
  </details>
</template>

<style scoped>
.signature { margin-bottom: 12px; }
canvas { display: block; width: 100%; max-width: 480px; aspect-ratio: 3 / 1; margin-top: 6px; border: 1.5px dashed var(--bordure); border-radius: 10px; background: #fff; touch-action: none; }
</style>
