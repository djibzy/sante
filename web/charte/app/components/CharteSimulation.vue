<script setup lang="ts">
// Le bandeau de « Voir comme » : qui l'on est, que rien n'est réel, et comment en sortir. Il reste
// en haut de l'écran, avec un cadre autour de la page.
import type { PersonnageSimule } from '../composables/useSimulation'

const { etat, ouvrir, outils, adresse, recommencer, quitter, avertir } = useSimulation()
const personnages = ref<PersonnageSimule[]>([])
const occupe = ref(false)

onMounted(async () => {
  if (!etat.value) return
  try {
    await ouvrir()
    personnages.value = (await outils()).find(o => o.cle === etat.value?.outil)?.personnages ?? []
  } catch { /* le bandeau dit pourquoi */ }
})

function changer(evenement: Event) {
  const choisi = personnages.value.find(p => p.cle === (evenement.target as HTMLSelectElement).value)
  if (choisi) location.href = adresse(choisi.chemin, choisi.cle)
}

async function toutRemettre() {
  occupe.value = true
  try {
    await recommencer()
    const ici = personnages.value.find(p => p.cle === etat.value?.personnage)
    location.href = adresse(ici?.chemin ?? '/', etat.value!.personnage)
  } catch {
    avertir('Les exemples ne se remettent pas pour le moment. Réessayez.')
    occupe.value = false
  }
}
</script>

<template>
  <section v-if="etat" class="simulation" aria-label="Simulation">
    <div class="simulation-ligne">
      <p v-if="etat.refus" role="alert"><strong>Simulation fermée.</strong> {{ etat.refus }}</p>
      <p v-else><strong>Simulation.</strong> Tout est inventé, rien n'est envoyé.</p>
      <div class="simulation-gestes">
        <label v-if="personnages.length > 1">
          <span>Voir comme</span>
          <select :value="etat.personnage" @change="changer">
            <option v-for="p in personnages" :key="p.cle" :value="p.cle">{{ p.libelle }}</option>
          </select>
        </label>
        <button v-if="!etat.refus && etat.outil !== 'accueil'" type="button" :disabled="occupe" @click="toutRemettre">{{ occupe ? 'Un instant…' : 'Recommencer' }}</button>
        <button type="button" @click="quitter">Quitter</button>
      </div>
    </div>
    <p v-if="etat.avis" class="simulation-avis" role="status">
      {{ etat.avis }} <button type="button" @click="avertir('')">Fermer</button>
    </p>
  </section>
  <div v-if="etat" class="simulation-cadre" aria-hidden="true" />
</template>

<style scoped>
.simulation { position: sticky; top: 0; z-index: 1000; background: #3b1d6e; color: #fff; font-size: 0.92rem; line-height: 1.35; }
.simulation-ligne { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 4px 16px; padding: 6px 16px; }
.simulation p { margin: 0; }
.simulation-ligne p { color: #fff; }
.simulation-gestes { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 8px; }
.simulation label { display: flex; align-items: center; gap: 6px; margin: 0; color: inherit; font-weight: 400; }
.simulation select, .simulation button {
  width: auto; min-height: 40px; margin: 0; padding: 4px 10px; border: 1px solid #ffffff8c; border-radius: 8px;
  background: #ffffff1f; color: #fff; font: inherit; cursor: pointer;
}
.simulation select { max-width: 13rem; }
.simulation option { background: #fff; color: #222; }
.simulation button:hover { background: #ffffff3d; }
.simulation button:focus-visible, .simulation select:focus-visible { outline: 3px solid #ffd54a; outline-offset: 2px; }
.simulation .simulation-avis { padding: 6px 16px; background: #ffd54a; color: #2b1a00; }
.simulation .simulation-avis button { min-height: 32px; border-color: #2b1a0080; color: inherit; background: transparent; }
.simulation-cadre { position: fixed; inset: 0; z-index: 999; border: 4px solid #3b1d6e; pointer-events: none; }
@media (max-width: 560px) {
  .simulation-ligne { padding: 6px 10px; }
  .simulation label span { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
  .simulation select { max-width: 10rem; }
}
@media print { .simulation, .simulation-cadre { display: none; } }
</style>
