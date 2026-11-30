<script setup lang="ts">
import type { Objectif, Referentiel } from '~/types/campagnes'

// Les cibles digitales : par réseau, format et compteur. Une cible est une hypothèse tant
// qu'elle n'a pas été approuvée ; le bilan le dit.
const props = defineProps<{ objectifs: Objectif[]; referentiel: Referentiel; envoi: boolean }>()
const emit = defineEmits<{ enregistrer: [objectifs: Objectif[]] }>()
const lignes = ref<Objectif[]>(props.objectifs.map(o => ({ ...o })))
watch(() => props.objectifs, (valeur) => {
  lignes.value = valeur.map(o => ({ ...o }))
})

const formats = (reseau: string) => Object.keys(props.referentiel.reseaux.find(r => r.cle === reseau)?.formats ?? {})
const mesures = (reseau: string, format: string) => props.referentiel.reseaux.find(r => r.cle === reseau)?.formats[format] ?? []

function ajouter() {
  const reseau = props.referentiel.reseaux[0]
  const format = Object.keys(reseau?.formats ?? {})[0] ?? ''
  lignes.value.push({
    reseau: reseau?.cle ?? '', format, mesure: reseau?.formats[format]?.[0] ?? '', cible: null, source: 'hypothese',
  })
}

function ajuster(ligne: Objectif) {
  if (!formats(ligne.reseau).includes(ligne.format)) ligne.format = formats(ligne.reseau)[0] ?? ''
  if (!mesures(ligne.reseau, ligne.format).includes(ligne.mesure)) ligne.mesure = mesures(ligne.reseau, ligne.format)[0] ?? ''
}
</script>

<template>
  <form class="carte fiche" @submit.prevent="emit('enregistrer', lignes.map(l => ({ ...l, cible: l.cible === null || (l.cible as unknown) === '' ? null : Number(l.cible) })))">
    <h3>Cibles</h3>
    <p class="rappel">Une vue n'est pas une personne : fixez des cibles par compteur, sans les additionner entre réseaux.</p>
    <p v-if="!lignes.length" class="aide">Aucune cible fixée.</p>
    <fieldset v-for="(l, i) in lignes" :key="i" class="cible">
      <legend class="visuellement-cache">Cible {{ i + 1 }}</legend>
      <div class="champ">
        <label :for="`cible-reseau-${i}`">Réseau</label>
        <select :id="`cible-reseau-${i}`" v-model="l.reseau" @change="ajuster(l)">
          <option v-for="r in referentiel.reseaux" :key="r.cle" :value="r.cle">{{ r.nom }}</option>
        </select>
      </div>
      <div class="champ">
        <label :for="`cible-format-${i}`">Format</label>
        <select :id="`cible-format-${i}`" v-model="l.format" @change="ajuster(l)">
          <option v-for="f in formats(l.reseau)" :key="f" :value="f">{{ referentiel.formats[f] ?? f }}</option>
        </select>
      </div>
      <div class="champ">
        <label :for="`cible-mesure-${i}`">Compteur</label>
        <select :id="`cible-mesure-${i}`" v-model="l.mesure">
          <option v-for="m in mesures(l.reseau, l.format)" :key="m" :value="m">{{ referentiel.mesures[m] ?? m }}</option>
        </select>
      </div>
      <div class="champ">
        <label :for="`cible-valeur-${i}`">Cible</label>
        <input :id="`cible-valeur-${i}`" v-model.number="l.cible" type="number" inputmode="numeric" min="0" required>
      </div>
      <div class="champ">
        <label :for="`cible-source-${i}`">Statut</label>
        <select :id="`cible-source-${i}`" v-model="l.source">
          <option value="hypothese">Hypothèse</option><option value="approuve">Approuvée</option>
        </select>
      </div>
      <button type="button" class="bouton bouton-discret" @click="lignes.splice(i, 1)">Retirer</button>
    </fieldset>
    <div class="boutons">
      <button type="button" class="bouton bouton-secondaire bouton-petit" @click="ajouter">Ajouter une cible</button>
      <button type="submit" class="bouton" :disabled="envoi">Enregistrer les cibles</button>
    </div>
  </form>
</template>

<style scoped>
.cible { display: grid; gap: 0 12px; grid-template-columns: repeat(auto-fit, minmax(min(100%, 150px), 1fr)); align-items: end; border-top: 1px dashed var(--bordure); padding-top: 10px; }
.cible .bouton { margin-bottom: 1rem; justify-self: start; }
</style>
