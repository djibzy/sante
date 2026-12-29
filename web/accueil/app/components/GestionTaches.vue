<script setup lang="ts">
// Confier une tâche, suivre celles de l'équipe, cocher ce qui est fait.
const { espace, equipe, nomDe, confier, terminer, retirer, lireEspace } = useGestion()
const { attente, erreur, agir } = useAction()
const saisie = reactive({ compte_id: '', titre: '', details: '', echeance: '' })
const taches = computed(() => espace.value?.taches ?? [])
const enCours = computed(() => taches.value.filter(t => !t.fait_le))
const faites = computed(() => taches.value.filter(t => t.fait_le))
const envoyer = () => agir(async () => {
  await confier({ ...saisie, echeance: saisie.echeance || null })
  Object.assign(saisie, { titre: '', details: '', echeance: '' })
})
const texte = (t: Tache) => `Bonjour ${nomDe(t.compte_id)}, une tâche vous attend : ${t.titre}.${t.echeance ? ` Pour le ${formaterDate(t.echeance)}.` : ''}`
</script>

<script lang="ts">
import type { Tache } from '../composables/useGestion'
</script>

<template>
  <div class="taches">
    <form class="carte bloc" @submit.prevent="envoyer">
      <h2>Confier une tâche</h2>
      <div class="rang">
        <div class="champ"><label for="tache-qui">À qui</label>
          <select id="tache-qui" v-model="saisie.compte_id" required>
            <option value="" disabled>Choisir une personne</option>
            <option v-for="p in equipe" :key="p.compte_id" :value="p.compte_id">{{ p.nom }}</option>
          </select>
        </div>
        <div class="champ"><label for="tache-echeance">Pour quand (facultatif)</label><input id="tache-echeance" v-model="saisie.echeance" type="date"></div>
      </div>
      <div class="champ"><label for="tache-titre">Quoi faire</label><input id="tache-titre" v-model="saisie.titre" minlength="3" maxlength="160" placeholder="Appeler les CSCom de la Commune IV" required></div>
      <div class="champ"><label for="tache-details">Détails (facultatif)</label><textarea id="tache-details" v-model="saisie.details" maxlength="1000" /></div>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <button type="submit" class="bouton" :disabled="attente">Confier</button>
    </form>

    <section aria-labelledby="titre-en-cours">
      <h2 id="titre-en-cours">En cours <span class="nombre">{{ enCours.length }}</span></h2>
      <p v-if="!enCours.length" class="vide">Aucune tâche en cours.</p>
      <article v-for="t in enCours" :key="t.id" class="carte tache">
        <div>
          <h3>{{ t.titre }}</h3>
          <p v-if="t.details" class="details">{{ t.details }}</p>
          <p class="aide">{{ nomDe(t.compte_id) }}<template v-if="t.echeance">, pour le {{ formaterDate(t.echeance) }}</template> <span v-if="enRetard(t)" class="pastille pastille-danger">En retard</span></p>
        </div>
        <div class="gestes">
          <GestionRappel :compte="t.compte_id" :objet="t.id" :texte="texte(t)" />
          <button type="button" class="bouton bouton-discret" :disabled="attente" @click="agir(async () => { await terminer(t); await lireEspace() })">C'est fait</button>
          <button type="button" class="bouton bouton-discret" :disabled="attente" @click="agir(() => retirer(t))">Retirer</button>
        </div>
      </article>
    </section>

    <details v-if="faites.length">
      <summary>Faites ces trente derniers jours ({{ faites.length }})</summary>
      <ul><li v-for="t in faites" :key="t.id">{{ t.titre }}, {{ nomDe(t.compte_id) }}, {{ formaterDateHeure(t.fait_le!) }}</li></ul>
    </details>
  </div>
</template>

<style scoped>
.taches { display: grid; gap: 32px; }
.bloc { display: grid; gap: 14px; padding: 20px; background: #fff; }
.bloc .champ { margin: 0; }
.bloc .bouton { justify-self: start; }
.rang { display: grid; gap: 14px; grid-template-columns: repeat(auto-fit, minmax(min(100%, 220px), 1fr)); }
section { display: grid; gap: 14px; }
.tache { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px 24px; padding: 16px 20px; background: #fff; }
.tache > div:first-child { flex: 1 1 280px; min-width: 0; }
h3 { margin: 0; font-size: 1.2rem; overflow-wrap: anywhere; }
.details { white-space: pre-line; }
.gestes { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 6px; }
.gestes .bouton { min-height: 44px; }
.vide { padding: 16px 20px; border: 1.5px dashed var(--bordure); border-radius: var(--rayon); }
summary { min-height: 44px; font-weight: 650; cursor: pointer; }
.alerte { margin: 0; }
</style>
