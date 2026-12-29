<script setup lang="ts">
import type { Fiche } from '~/types/annuaire'

// Les six points d'une fiche. Avec « confirmes », chacun porte la case que l'équipe coche quand le
// centre l'a confirmé.
const fiche = defineModel<Fiche>('fiche', { required: true })
const confirmes = defineModel<string[]>('confirmes')
const { referentiel } = await useReferentiel()

function ouvrirJour(i: number, ouvert: boolean) {
  fiche.value.horaires[i] = ouvert ? { ...(fiche.value.horaires[i - 1] ?? { ouvre: '08:00', ferme: '16:00' }) } : null
}
function basculerPause(i: number) {
  const h = fiche.value.horaires[i]
  if (!h) return
  if (h.pause_debut) {
    delete h.pause_debut
    delete h.pause_fin
  } else {
    h.pause_debut = '12:00'
    h.pause_fin = '14:00'
  }
}
function commeLundi() {
  for (let i = 1; i < 5; i++) fiche.value.horaires[i] = fiche.value.horaires[0] ? { ...fiche.value.horaires[0] } : null
}

const position = ref('')
const lieu = computed({
  get: () => lieuDe(fiche.value),
  set: (l) => {
    fiche.value.latitude = l?.latitude ?? null
    fiche.value.longitude = l?.longitude ?? null
    position.value = ''
  },
})
const carte = ref(false)
const colle = ref('')
function lireColle() {
  if (!colle.value.trim()) return
  const lu = lirePosition(colle.value)
  if (typeof lu === 'string') {
    position.value = lu
    return
  }
  lieu.value = lu
  colle.value = ''
  carte.value = true // on voit tout de suite si c'est le bon endroit
}
function prendrePosition() {
  position.value = 'Recherche de la position…'
  navigator.geolocation.getCurrentPosition(
    ({ coords }) => {
      if (!dansBamako(coords)) {
        position.value = 'Vous n\'êtes pas à Bamako : placez le centre sur la carte.'
        return
      }
      lieu.value = { latitude: arrondir(coords.latitude), longitude: arrondir(coords.longitude) }
      position.value = `Position prise, à ${Math.round(coords.accuracy)} m près.`
    },
    () => { position.value = 'Le téléphone n\'a pas donné sa position. Autorisez-la, puis réessayez.' },
    { enableHighAccuracy: true, timeout: 20_000 },
  )
}
</script>

<template>
  <div>
    <fieldset>
      <legend>Nom</legend>
      <div class="champ"><label for="nom">Nom du centre, comme sur sa façade</label><input id="nom" v-model="fiche.nom" maxlength="160" minlength="3" required></div>
      <label v-if="confirmes" class="confirme"><input v-model="confirmes" type="checkbox" value="nom"> Nom confirmé</label>
    </fieldset>
    <fieldset>
      <legend>Type</legend>
      <div class="champ">
        <label for="type">Type de centre</label>
        <select id="type" v-model="fiche.type" required><option v-for="t in referentiel?.types" :key="t.code" :value="t.code">{{ t.nom }}</option></select>
      </div>
      <label v-if="confirmes" class="confirme"><input v-model="confirmes" type="checkbox" value="type"> Type confirmé</label>
    </fieldset>
    <fieldset>
      <legend>Téléphone</legend>
      <div class="grille-champs">
        <div class="champ"><label for="telephone">Numéro du centre</label><input id="telephone" v-model="fiche.telephone" type="tel" inputmode="tel" placeholder="20 22 12 34" required></div>
        <div class="champ"><label for="telephone-2">Autre numéro (facultatif)</label><input id="telephone-2" v-model="fiche.telephone_2" type="tel" inputmode="tel"></div>
      </div>
      <p class="aide">Le numéro du centre, jamais le numéro personnel d'un soignant.</p>
      <label v-if="confirmes" class="confirme"><input v-model="confirmes" type="checkbox" value="telephone"> Téléphone confirmé</label>
    </fieldset>
    <fieldset>
      <legend>Lieu</legend>
      <div class="grille-champs">
        <div class="champ">
          <label for="commune">Commune</label>
          <select id="commune" v-model="fiche.commune" required>
            <option value="" disabled>Choisissez</option>
            <option v-for="c in referentiel?.communes" :key="c.code" :value="c.code">{{ c.nom }}</option>
          </select>
        </div>
        <div class="champ"><label for="quartier">Quartier</label><input id="quartier" v-model="fiche.quartier" maxlength="80" minlength="2" required></div>
      </div>
      <div class="champ"><label for="repere">Repère pour trouver</label><input id="repere" v-model="fiche.repere" maxlength="240" placeholder="Face à la mairie, portail vert"></div>
      <div class="boutons">
        <button type="button" class="bouton bouton-secondaire" @click="prendrePosition">Je suis devant : prendre la position</button>
        <button type="button" class="bouton bouton-secondaire" :aria-expanded="carte" @click="carte = !carte">{{ carte ? 'Fermer la carte' : 'Placer sur la carte' }}</button>
        <button v-if="lieu" type="button" class="bouton bouton-discret" @click="lieu = null">Effacer la position</button>
      </div>
      <template v-if="carte">
        <p class="aide">Touchez la porte du centre. Le repère se déplace aussi avec le doigt.</p>
        <LazyCarteBamako v-model:lieu="lieu" placer />
      </template>
      <div class="champ colle">
        <label for="colle">Ou coller un lien Google Maps, ou ses deux nombres</label>
        <input id="colle" v-model="colle" autocomplete="off" placeholder="12.6392, -8.0029" @change="lireColle" @keydown.enter.prevent="lireColle">
      </div>
      <p class="aide" role="status">{{ position || (fiche.latitude === null ? 'Sans position, le centre n\'est pas sur la carte et n\'a pas d\'itinéraire.' : `Position : ${fiche.latitude}, ${fiche.longitude}`) }}</p>
      <label v-if="confirmes" class="confirme"><input v-model="confirmes" type="checkbox" value="lieu"> Lieu confirmé</label>
    </fieldset>
    <fieldset>
      <legend>Horaires</legend>
      <label class="case"><input v-model="fiche.toujours_ouvert" type="checkbox"> Ouvert 24 h/24, tous les jours</label>
      <template v-if="!fiche.toujours_ouvert">
        <div v-for="(jour, i) in JOURS" :key="jour" class="jour">
          <label class="case"><input type="checkbox" :checked="!!fiche.horaires[i]" @change="ouvrirJour(i, ($event.target as HTMLInputElement).checked)"> {{ jour }}</label>
          <span v-if="fiche.horaires[i]" class="heures">
            <input v-model="fiche.horaires[i]!.ouvre" type="time" :aria-label="`${jour}, ouverture`" required> à
            <input v-model="fiche.horaires[i]!.ferme" type="time" :aria-label="`${jour}, fermeture`" required>
            <span v-if="fiche.horaires[i]!.pause_debut" class="pause">
              Pause de <input v-model="fiche.horaires[i]!.pause_debut" type="time" :aria-label="`${jour}, début de la pause`" required> à
              <input v-model="fiche.horaires[i]!.pause_fin" type="time" :aria-label="`${jour}, fin de la pause`" required>
            </span>
            <button v-if="fiche.horaires[i]!.pause_debut || fiche.horaires[i]!.ouvre < fiche.horaires[i]!.ferme" type="button" class="bouton bouton-discret" @click="basculerPause(i)">{{ fiche.horaires[i]!.pause_debut ? 'Sans pause' : 'Ajouter une pause' }}<span class="visuellement-cache">, {{ jour }}</span></button>
          </span>
          <span v-else class="aide">Fermé</span>
        </div>
        <button type="button" class="bouton bouton-discret" @click="commeLundi">Mardi à vendredi comme lundi</button>
        <label class="case"><input v-model="fiche.ferme_les_feries" type="checkbox"> Fermé les jours fériés</label>
      </template>
      <label v-if="confirmes" class="confirme"><input v-model="confirmes" type="checkbox" value="horaires"> Horaires confirmés</label>
    </fieldset>
    <fieldset>
      <legend>Services</legend>
      <div class="services">
        <label v-for="s in referentiel?.services" :key="s.code" class="case"><input v-model="fiche.services" type="checkbox" :value="s.code"> {{ s.nom }}</label>
      </div>
      <label v-if="confirmes" class="confirme"><input v-model="confirmes" type="checkbox" value="services"> Services confirmés</label>
    </fieldset>
  </div>
</template>

<style scoped>
fieldset { min-width: 0; margin: 0; padding: 14px 0 18px; border: 0; border-top: 1px solid var(--bordure); }
legend { float: left; width: 100%; padding: 0; margin-bottom: 8px; font-family: var(--police-titres); font-size: 1.15rem; }
legend + * { clear: both; }
.grille-champs { margin-top: 0; }
.colle { margin-top: 14px; }
.case { margin: 6px 0; }
.jour { display: grid; grid-template-columns: 8em minmax(0, 1fr); align-items: center; min-height: 48px; }
.heures { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }
.pause { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }
.heures input { min-height: 44px; padding: 0 8px; border: 1.5px solid var(--bordure); border-radius: 10px; background: var(--surface); color: inherit; font: inherit; }
@media (max-width: 480px) { .jour { grid-template-columns: minmax(0, 1fr); padding-bottom: 8px; } }
.services { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); }
.confirme { display: flex; align-items: center; gap: 10px; min-height: 48px; margin-top: 10px; padding: 8px 14px; border-radius: 10px; background: var(--fond-doux); font-weight: 650; cursor: pointer; }
.confirme:has(:checked) { background: var(--primaire-clair); color: var(--primaire-fonce); }
.confirme input { width: 24px; height: 24px; accent-color: var(--primaire); }
</style>
