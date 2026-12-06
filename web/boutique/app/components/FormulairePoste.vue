<script setup lang="ts">
import type { Autorisation, Postes } from '~/types/equipe'

// Nom du poste et autorisations à cocher, par groupe. Une autorisation que l'on n'a pas
// soi-même ne se coche pas.
defineProps<{ groupes: Postes['groupes'], permise: (code: Autorisation) => boolean }>()
const nom = defineModel<string>('nom', { required: true })
const description = defineModel<string>('description', { required: true })
const autorisations = defineModel<Autorisation[]>('autorisations', { required: true })
const id = useId()
</script>

<template>
  <div class="formulaire-poste">
    <div class="champ">
      <label :for="`${id}-nom`">Nom du poste</label>
      <input :id="`${id}-nom`" v-model="nom" required minlength="2" maxlength="60" placeholder="Vendeuse, responsable des devis…">
    </div>
    <div class="champ">
      <label :for="`${id}-description`">Description (facultatif)</label>
      <input :id="`${id}-description`" v-model="description" maxlength="300">
    </div>
    <fieldset v-for="g in groupes" :key="g.titre" class="groupe">
      <legend>{{ g.titre }}</legend>
      <label v-for="a in g.autorisations" :key="a.code" class="case" :class="{ grisee: !permise(a.code) }">
        <input v-model="autorisations" type="checkbox" :value="a.code" :disabled="!permise(a.code) && !autorisations.includes(a.code)">
        <span>{{ a.libelle }}</span>
      </label>
    </fieldset>
  </div>
</template>

<style scoped>
.formulaire-poste { display: grid; gap: 10px; }
.groupe { border: 1.5px solid var(--bordure); border-radius: 10px; padding: 8px 12px 10px; margin: 0; display: grid; gap: 4px; }
.groupe legend { font-weight: 650; padding: 0 4px; }
.case { display: flex; gap: 10px; align-items: flex-start; min-height: 36px; padding: 4px 0; cursor: pointer; }
.case input { margin-top: 4px; width: 18px; height: 18px; flex: none; }
.case.grisee { color: var(--texte-doux); cursor: not-allowed; }
</style>
