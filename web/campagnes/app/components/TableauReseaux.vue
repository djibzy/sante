<script setup lang="ts">
import type { Choix, LigneReseaux } from '~/types/campagnes'

// Le tableau à vérifier avant que les supports partent vers les bénévoles : pour chaque fichier,
// son format détecté, les réseaux proposés (une pastille allumée par réseau, éteinte d'un clic)
// et son jour de publication. On corrige ici, puis on dépose ou on enregistre tout d'un coup.
const props = defineProps<{ lignes: LigneReseaux[]; cibles: Choix[]; legende: string }>()

const libelles = computed(() => new Map(props.cibles.map(c => [c.cle, c.libelle])))
const libelle = (cle: string) => libelles.value.get(cle) ?? cle

/** Les pastilles d'une ligne : ce que permet son format, plus ce qui a été ajouté à la main. */
function pastilles(l: LigneReseaux): string[] {
  const vues = new Set([...l.compatibles, ...l.cibles])
  return props.cibles.map(c => c.cle).filter(c => vues.has(c))
}

function basculer(l: LigneReseaux, cle: string) {
  l.cibles = l.cibles.includes(cle) ? l.cibles.filter(c => c !== cle) : [...l.cibles, cle]
  l.corrigee = true
}

function ajouter(l: LigneReseaux, evenement: Event) {
  const champ = evenement.target as HTMLSelectElement
  if (champ.value && !l.cibles.includes(champ.value)) {
    l.cibles = [...l.cibles, champ.value]
    l.corrigee = true
  }
  champ.value = ''
}

function changerJour(l: LigneReseaux, jour: string) {
  l.jour = jour || null
  l.corrigee = true
}

const gardees = computed(() => props.lignes.filter(l => l.garder))
const sansReseau = computed(() => gardees.value.filter(l => !l.cibles.length).length)
const sansJour = computed(() => gardees.value.filter(l => !l.jour).length)

/** Appliquer un jour à toutes les lignes qui n'en ont pas. */
const jourPourTous = ref('')
function remplirLesJours() {
  if (!jourPourTous.value) return
  for (const l of props.lignes) if (!l.jour) changerJour(l, jourPourTous.value)
}
</script>

<template>
  <div class="tableau-reseaux">
    <p class="aide" role="status">
      {{ gardees.length }} fichier{{ gardees.length > 1 ? 's' : '' }} retenu{{ gardees.length > 1 ? 's' : '' }}.
      <template v-if="sansReseau"> {{ sansReseau }} sans réseau : {{ sansReseau > 1 ? 'ils vaudront' : 'il vaudra' }} pour tous.</template>
      <template v-if="sansJour"> {{ sansJour }} sans jour.</template>
      Une pastille pleine est un réseau retenu ; touchez-la pour l'enlever ou la remettre.
    </p>
    <div v-if="sansJour" class="jour-pour-tous">
      <label for="jour-pour-tous">Jour pour les fichiers qui n'en ont pas</label>
      <ChampDate id="jour-pour-tous" v-model="jourPourTous" />
      <button type="button" class="bouton bouton-discret bouton-petit" :disabled="!jourPourTous" @click="remplirLesJours">Appliquer</button>
    </div>
    <div class="tableau-defilant" tabindex="0" role="region" :aria-label="legende">
      <table class="tableau">
        <caption class="visuellement-cache">{{ legende }}</caption>
        <thead>
          <tr><th scope="col">Garder</th><th scope="col">Fichier</th><th scope="col">Format</th><th scope="col">Réseaux</th><th scope="col">Jour</th></tr>
        </thead>
        <tbody>
          <tr v-for="l in lignes" :key="l.cle" :class="{ ecartee: !l.garder }">
            <td><input v-model="l.garder" type="checkbox" :aria-label="`Garder ${l.nom}`"></td>
            <th scope="row">
              <span class="nom">{{ l.nom }}</span>
              <span v-if="l.dossier" class="aide dossier">{{ l.dossier }}</span>
              <span v-if="l.miniature" class="aide">+ miniature : {{ l.miniature }}</span>
            </th>
            <td class="format">
              {{ l.libelle_forme || (l.type === 'application/pdf' ? 'Document PDF' : 'Non mesuré') }}
              <span v-if="l.largeur && l.hauteur" class="aide">{{ l.largeur }} × {{ l.hauteur }}</span>
            </td>
            <td>
              <div class="pastilles">
                <button
                  v-for="c in pastilles(l)" :key="c" type="button" class="pastille-reseau"
                  :class="{ allumee: l.cibles.includes(c) }" :aria-pressed="l.cibles.includes(c)" :disabled="!l.garder"
                  @click="basculer(l, c)"
                >{{ libelle(c) }}</button>
                <select class="ajout" :aria-label="`Ajouter un réseau à ${l.nom}`" :disabled="!l.garder" @change="ajouter(l, $event)">
                  <option value="">+ autre</option>
                  <option v-for="c in cibles.filter(x => !l.cibles.includes(x.cle))" :key="c.cle" :value="c.cle">{{ c.libelle }}</option>
                </select>
              </div>
              <span v-if="!l.cibles.length" class="aide">Pour tous les réseaux</span>
            </td>
            <td class="jour">
              <ChampDate :model-value="l.jour" :aria-label="`Jour de ${l.nom}`" @update:model-value="changerJour(l, $event)" />
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<style scoped>
.tableau-reseaux { margin: 8px 0; }
.tableau th[scope="row"] { font-weight: 500; min-width: 180px; }
.nom { display: block; overflow-wrap: anywhere; }
.dossier { display: block; overflow-wrap: anywhere; }
.format { white-space: nowrap; }
.format .aide { display: block; }
.jour { min-width: 130px; }
.ecartee { opacity: 0.5; }
.pastilles { display: flex; flex-wrap: wrap; gap: 4px; align-items: center; }
.pastille-reseau { border: 1px solid var(--bordure); background: transparent; color: inherit; border-radius: 999px; padding: 2px 10px; font-size: 0.85em; cursor: pointer; text-decoration: line-through; opacity: 0.7; }
.pastille-reseau.allumee { background: var(--primaire, #8b1d2c); border-color: var(--primaire, #8b1d2c); color: #fff; text-decoration: none; opacity: 1; }
.pastille-reseau:disabled { cursor: not-allowed; }
.ajout { font-size: 0.85em; padding: 2px 4px; width: auto; }
.jour-pour-tous { display: flex; flex-wrap: wrap; gap: 6px 10px; align-items: center; margin-bottom: 8px; }
</style>
