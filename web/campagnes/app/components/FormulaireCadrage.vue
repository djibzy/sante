<script setup lang="ts">
import type { Structure } from '~/types/campagnes'
import type { Cadrage } from '~/utils/cadrage'

// Le cadrage d'une campagne : pour qui, où, quand, pour changer quoi. Des textes courts
// (200 caractères), jamais d'information sur la santé d'une personne.
const props = defineProps<{ initial: Cadrage; structures: Structure[]; libelle: string; envoi: boolean }>()
const emit = defineEmits<{ enregistrer: [cadrage: Cadrage] }>()
const fiche = reactive<Cadrage>({ ...props.initial })
watch(() => props.initial, valeur => Object.assign(fiche, valeur))
</script>

<template>
  <form class="carte fiche" @submit.prevent="emit('enregistrer', { ...fiche })">
    <p class="rappel">Textes courts, 200 caractères au plus. N'écrivez jamais d'information de santé sur une personne.</p>
    <div class="grille-champs">
      <div class="champ large">
        <label for="nom">Nom de la campagne</label>
        <input id="nom" v-model="fiche.nom" required minlength="2" maxlength="200">
      </div>
      <div class="champ large">
        <label for="theme">Thème</label>
        <input id="theme" v-model="fiche.theme" maxlength="200" placeholder="Prévention et dépistage">
      </div>
    </div>
    <fieldset>
      <legend>Mode</legend>
      <div class="choix">
        <label><input v-model="fiche.mode" type="radio" value="mixte"> Terrain et digital</label>
        <label><input v-model="fiche.mode" type="radio" value="physique"> Terrain seulement</label>
        <label><input v-model="fiche.mode" type="radio" value="digitale"> Digital seulement</label>
      </div>
    </fieldset>
    <div class="grille-champs">
      <div class="champ">
        <label for="debut">Début</label>
        <input id="debut" v-model="fiche.debut_le" type="date">
      </div>
      <div class="champ">
        <label for="fin">Fin</label>
        <input id="fin" v-model="fiche.fin_le" type="date" :min="fiche.debut_le || undefined">
      </div>
      <div class="champ">
        <label for="region">Région</label>
        <input id="region" v-model="fiche.region" maxlength="100">
      </div>
      <div class="champ">
        <label for="commune">Commune</label>
        <input id="commune" v-model="fiche.commune" maxlength="100" placeholder="Bamako">
      </div>
      <div v-if="fiche.mode !== 'digitale'" class="champ large">
        <label for="lieux">Lieux de terrain</label>
        <input id="lieux" v-model="fiche.lieux" maxlength="200" placeholder="Lafiabougou, Hamdallaye">
      </div>
      <div class="champ large">
        <label for="public">Public visé</label>
        <input id="public" v-model="fiche.public" maxlength="200" placeholder="Jeunes de 18 à 30 ans">
      </div>
      <div class="champ">
        <label for="audience">Taille estimée du public</label>
        <input id="audience" v-model.number="fiche.taille_audience" type="number" inputmode="numeric" min="0" max="30000000">
      </div>
      <div class="champ">
        <label for="langues">Langues</label>
        <input id="langues" v-model="fiche.langues" maxlength="200" placeholder="Français, bambara">
      </div>
      <div class="champ large">
        <label for="objectif">Objectif</label>
        <input id="objectif" v-model="fiche.objectif" maxlength="200">
        <span class="aide">Ce que la campagne veut obtenir, en une phrase mesurable.</span>
      </div>
      <div class="champ large">
        <label for="changement">Changement attendu</label>
        <input id="changement" v-model="fiche.changement" maxlength="200">
        <span class="aide">Ce que le public saura ou fera de différent après la campagne.</span>
      </div>
      <div class="champ large">
        <label for="constat">Situation de départ</label>
        <input id="constat" v-model="fiche.constat" maxlength="200" placeholder="Un jeune sur trois ne sait pas où se faire dépister dans la commune">
        <span class="aide">Ce que l'on sait avant de commencer : le problème, en une phrase. Un constat général, jamais un cas.</span>
      </div>
      <div class="champ large">
        <label for="sources">Sources de ce constat</label>
        <input id="sources" v-model="fiche.sources_constat" maxlength="200" placeholder="Enquête de la mairie, 2025 ; entretiens avec deux centres de santé">
      </div>
      <div v-if="fiche.mode !== 'physique'" class="champ large">
        <label for="canaux">Canaux de diffusion</label>
        <input id="canaux" v-model="fiche.canaux" maxlength="400" placeholder="Facebook, WhatsApp, radio">
        <span class="aide">Séparés par des virgules.</span>
      </div>
      <div class="champ large">
        <label for="structure">Structure qui porte ou demande la campagne</label>
        <select id="structure" v-model="fiche.structure_id">
          <option value="">Aucune (campagne de Yasal Santé)</option>
          <option v-for="s in structures" :key="s.id" :value="s.id">{{ s.nom }}</option>
        </select>
        <span class="aide">Avec une structure, son accord sur le périmètre est demandé avant le lancement. <NuxtLink to="/structures">Gérer les structures</NuxtLink></span>
      </div>
    </div>
    <label class="case">
      <input v-model="fiche.relecture_clinique_requise" type="checkbox">
      <span>Les messages parlent de santé : un professionnel désigné les relit avant diffusion.</span>
    </label>
    <label class="case">
      <input v-model="fiche.portail_partenaire" type="checkbox">
      <span>Ouvrir l'espace partenaire : les partenaires habilités voient les activités partagées et les totaux relus.</span>
    </label>
    <div v-if="fiche.portail_partenaire" class="champ">
      <label for="objectif-partenaire">Ce qui est attendu des partenaires</label>
      <input id="objectif-partenaire" v-model="fiche.objectif_partenaire" maxlength="200">
    </div>
    <label class="case">
      <input v-model="fiche.recrutement_ouvert" type="checkbox">
      <span>Ouvrir le recrutement des bénévoles : la campagne est proposée à qui demande un espace de bénévole, et elle a son lien d'inscription.</span>
    </label>
    <div class="champ fin-conservation">
      <label for="conservation">Fin de conservation des données nominatives</label>
      <input id="conservation" v-model="fiche.conservation_jusqu_au" type="date" :min="fiche.fin_le || undefined">
      <span class="aide">Vide : 30 jours après la fin de la campagne. Passé cette date, plus aucune mission ni relevé ne s'écrit.</span>
    </div>
    <div class="boutons">
      <button type="submit" class="bouton" :disabled="envoi">{{ libelle }}</button>
      <slot />
    </div>
  </form>
</template>

<style scoped>
.fin-conservation { max-width: 420px; }
</style>
