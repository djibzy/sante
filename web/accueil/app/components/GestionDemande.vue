<script setup lang="ts">
// Une demande de mise en ligne : ce qui changerait, puis « Mettre en ligne » ou « Renvoyer ».
import type { Demande } from '../composables/useGestion'

const props = defineProps<{ demande: Demande & { outil: 'annuaire' | 'professionnels' | 'formation' | 'campagnes' } }>()
const { nomDe, nomOutil, lien, decider } = useGestion()
const { attente, erreur, agir } = useAction()
const renvoi = ref(false)
const motif = ref('')
const titre = `demande-${props.demande.id}`
</script>

<template>
  <article class="carte demande" :aria-labelledby="titre">
    <p class="surtitre"><span class="pastille">{{ nomOutil(demande.outil) }}</span> {{ demande.nom }}</p>
    <h3 :id="titre">{{ demande.titre }}</h3>
    <p class="aide">Envoyé par {{ nomDe(demande.auteur_id) || 'un membre de l\'équipe' }}, {{ formaterDateHeure(demande.cree_le) }}</p>
    <details>
      <summary>Lire avant de décider</summary>
      <dl>
        <div v-for="(l, i) in demande.lignes" :key="i">
          <dt>{{ l.nom }}</dt>
          <dd>
            <template v-if="l.avant !== null"><span class="avant"><span class="visuellement-cache">Avant : </span>{{ l.avant || 'vide' }}</span> <strong><span class="visuellement-cache">Après : </span>{{ l.valeur || 'vide' }}</strong></template>
            <template v-else>{{ l.valeur }}</template>
          </dd>
        </div>
      </dl>
      <a v-if="demande.chemin" :href="lien(demande)">Ouvrir dans {{ nomOutil(demande.outil) }}</a>
    </details>
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <form v-if="renvoi" class="renvoi" @submit.prevent="agir(() => decider(demande, false, motif))">
      <div class="champ"><label :for="`${titre}-motif`">Ce qui est à revoir</label><textarea :id="`${titre}-motif`" v-model="motif" maxlength="500" required /></div>
      <div class="gestes">
        <button type="submit" class="bouton" :disabled="attente">Renvoyer</button>
        <button type="button" class="bouton bouton-discret" @click="renvoi = false">Annuler</button>
      </div>
    </form>
    <div v-else class="gestes">
      <button type="button" class="bouton" :disabled="attente" @click="agir(() => decider(demande, true))">Mettre en ligne</button>
      <button type="button" class="bouton bouton-secondaire" :disabled="attente" @click="renvoi = true">Renvoyer</button>
    </div>
  </article>
</template>

<style scoped>
.demande { display: grid; gap: 10px; padding: 18px 20px; background: #fff; }
.surtitre { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 10px; font-size: 0.92rem; }
h3 { margin: 0; font-size: 1.3rem; overflow-wrap: anywhere; }
summary { display: flex; align-items: center; min-height: 44px; font-weight: 650; color: var(--primaire); cursor: pointer; }
summary::before { content: '+'; width: 1.2em; font-size: 1.2em; }
details[open] summary::before { content: '−'; }
dl { margin: 0 0 8px; }
dl div { display: grid; gap: 2px 14px; padding: 8px 0; border-top: 1px solid var(--bordure); }
@media (min-width: 620px) { dl div { grid-template-columns: 170px 1fr; } }
dt { color: var(--texte-doux); font-size: 0.92rem; }
dd { margin: 0; white-space: pre-line; overflow-wrap: anywhere; }
.avant { color: var(--texte-doux); text-decoration: line-through; }
.gestes { display: flex; flex-wrap: wrap; gap: 10px; }
.renvoi .champ { margin: 0 0 10px; }
.alerte { margin: 0; }
</style>
