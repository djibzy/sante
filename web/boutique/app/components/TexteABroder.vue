<script setup lang="ts">
import type { CouleurFil, Ecriture } from '~/utils/broderie'

// Le nom et la fonction, chacun sur sa ligne, puis la couleur du fil et l'écriture. Le texte
// remonte en une seule valeur, « Nom, fonction », comme il est gardé avec la commande. Un badge
// se grave : ni fil ni écriture à choisir.
const props = defineProps<{ prefixe: string, tissu?: string | null, grave?: boolean }>()
const texte = defineModel<string>('texte', { required: true })
const fil = defineModel<CouleurFil | null>('fil', { default: null })
const ecriture = defineModel<Ecriture | null>('ecriture', { default: null })

const saisie = reactive({ nom: '', fonction: '' })
// Un texte venu d'ailleurs (l'accueil, un en-tête effacé) remplace la saisie ; le nôtre, non.
watch(texte, (nouveau) => {
  if (nouveau === texteBrode(saisie.nom, saisie.fonction)) return
  ;[saisie.nom, saisie.fonction] = lignesBrodees(nouveau)
}, { immediate: true })
watch(saisie, () => { texte.value = texteBrode(saisie.nom, saisie.fonction) })
const verbe = computed(() => (props.grave ? 'graver' : 'broder'))
</script>

<template>
  <fieldset class="texte-a-broder">
    <legend>Texte à {{ verbe }} (facultatif)</legend>
    <div class="lignes-brodees">
      <div class="champ">
        <label :for="`${prefixe}-nom`">Nom à {{ verbe }}</label>
        <input :id="`${prefixe}-nom`" v-model="saisie.nom" :maxlength="SIGNES_PAR_LIGNE" autocomplete="off" placeholder="Aminata Traoré">
      </div>
      <div class="champ">
        <label :for="`${prefixe}-fonction`">Fonction, sur la ligne du dessous</label>
        <input :id="`${prefixe}-fonction`" v-model="saisie.fonction" :maxlength="SIGNES_PAR_LIGNE" autocomplete="off" placeholder="Sage-femme">
      </div>
    </div>
    <p class="aide">{{ SIGNES_PAR_LIGNE }} signes au plus par ligne, espaces compris.</p>

    <ChoixDuFil v-if="texte && !grave" v-model:fil="fil" v-model:ecriture="ecriture" :prefixe="prefixe" :texte="texte" :tissu="tissu" />
    <slot />
  </fieldset>
</template>

<style scoped>
.texte-a-broder { border: 0; padding: 0; margin: 0 0 14px; min-width: 0; display: grid; gap: 8px; }
.texte-a-broder legend { padding: 0; margin-bottom: 8px; font-weight: 700; }
.texte-a-broder p { margin: 0; }
.lignes-brodees { display: grid; gap: 10px; grid-template-columns: repeat(auto-fit, minmax(min(100%, 200px), 1fr)); }
.lignes-brodees .champ { margin: 0; }
</style>
