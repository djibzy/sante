<script setup lang="ts">
// Une date toujours saisie et lue en jour/mois/année (06/12/2026), quelle que soit la langue du
// navigateur : le champ « date » du navigateur s'affiche à l'américaine (12/06/2026) sur un
// téléphone réglé en anglais, et le 6 décembre devient le 12 juin. La valeur reste au format
// AAAA-MM-JJ, comme celle du champ du navigateur ; vide tant que la date n'est pas complète.
const props = defineProps<{ modelValue?: string | null, min?: string | null, max?: string | null }>()
const emit = defineEmits<{ 'update:modelValue': [valeur: string] }>()

const champ = ref<HTMLInputElement | null>(null)
const texte = ref(versTexte(props.modelValue))

function versTexte(iso?: string | null): string {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso ?? '')
  return m ? `${m[3]}/${m[2]}/${m[1]}` : ''
}

/** « 06/12/2026 » → « 2026-12-06 », ou null si la date n'existe pas (31/02, mois 13…). */
function versIso(saisie: string): string | null {
  const m = /^(\d{2})\/(\d{2})\/(\d{4})$/.exec(saisie)
  if (!m) return null
  const [jour, mois, annee] = [Number(m[1]), Number(m[2]), Number(m[3])]
  const d = new Date(Date.UTC(annee, mois - 1, jour))
  if (d.getUTCFullYear() !== annee || d.getUTCMonth() !== mois - 1 || d.getUTCDate() !== jour) return null
  return `${m[3]}-${m[2]}-${m[1]}`
}

/** Les barres s'écrivent toutes seules : on tape 06122026, on lit 06/12/2026. */
function mettreEnForme(saisie: string): string {
  const chiffres = saisie.replace(/\D/g, '').slice(0, 8)
  return [chiffres.slice(0, 2), chiffres.slice(2, 4), chiffres.slice(4)].filter(Boolean).join('/')
}

function verifier(iso: string | null) {
  let message = ''
  if (texte.value && !iso) message = 'Date à écrire en jour/mois/année, par exemple 06/12/2026.'
  else if (iso && props.min && iso < props.min) message = `Date au plus tôt le ${versTexte(props.min)}.`
  else if (iso && props.max && iso > props.max) message = `Date au plus tard le ${versTexte(props.max)}.`
  champ.value?.setCustomValidity(message)
}

function saisir(e: Event) {
  const cible = e.target as HTMLInputElement
  texte.value = mettreEnForme(cible.value)
  cible.value = texte.value
  const iso = versIso(texte.value)
  verifier(iso)
  const valeur = iso ?? ''
  if (valeur !== (props.modelValue ?? '')) emit('update:modelValue', valeur)
}

// Valeur changée de l'extérieur (fiche rechargée, formulaire vidé) : le texte la suit, sauf
// pendant une saisie en cours qui ne forme pas encore une date.
watch(() => props.modelValue, (valeur) => {
  if ((valeur ?? '') !== (versIso(texte.value) ?? '')) texte.value = versTexte(valeur)
  verifier(versIso(texte.value))
})
watch(() => [props.min, props.max], () => verifier(versIso(texte.value)))
onMounted(() => verifier(versIso(texte.value)))
</script>

<template>
  <input
    ref="champ"
    type="text"
    inputmode="numeric"
    autocomplete="off"
    placeholder="jj/mm/aaaa"
    maxlength="10"
    :value="texte"
    @input="saisir"
  >
</template>
