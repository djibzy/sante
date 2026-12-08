<script setup lang="ts">
import type { EnTete, TypeEnTete } from '~/types/catalogue'

// Papeterie : l'en-tête à imprimer, saisi sur la fiche. Il est gardé sur cet appareil (et, avec un
// compte, retrouvé dans les commandes passées : « Vos en-têtes déjà commandés ») pour la
// prochaine commande. Pour un ordonnancier, le prescripteur et son numéro d'inscription à l'Ordre
// sont exigés : l'équipe vérifie ce numéro avant toute impression.
const props = defineProps<{ type: TypeEnTete }>()
const modele = defineModel<EnTete>({ required: true })
const ordonnancier = computed(() => props.type === 'prescripteur')
</script>

<template>
  <fieldset class="saisie-en-tete">
    <legend>{{ ordonnancier ? 'En-tête du prescripteur' : 'En-tête de votre structure' }}</legend>
    <div class="champ">
      <label for="en-tete-structure">Nom de la structure</label>
      <input id="en-tete-structure" v-model="modele.structure" maxlength="160" required autocomplete="organization" placeholder="Cabinet médical Kabala">
    </div>
    <template v-if="ordonnancier">
      <div class="champ">
        <label for="en-tete-prescripteur">Prescripteur</label>
        <input id="en-tete-prescripteur" v-model="modele.prescripteur" maxlength="120" required autocomplete="name" placeholder="Dr Awa Coulibaly">
      </div>
      <div class="champ">
        <label for="en-tete-qualification">Qualification (facultatif)</label>
        <input id="en-tete-qualification" v-model="modele.qualification" maxlength="120" placeholder="Médecin généraliste">
      </div>
      <div class="champ">
        <label for="en-tete-ordre">Numéro d'inscription à l'Ordre</label>
        <input id="en-tete-ordre" v-model="modele.numero_ordre" maxlength="40" required>
        <span class="aide">Nous vérifions ce numéro avant d'imprimer : pas d'ordonnancier sans prescripteur inscrit.</span>
      </div>
    </template>
    <div class="champ">
      <label for="en-tete-adresse">Adresse (facultatif)</label>
      <input id="en-tete-adresse" v-model="modele.adresse" maxlength="200" autocomplete="street-address" placeholder="Kalaban Coura, rue 210, Bamako">
    </div>
    <div class="deux">
      <div class="champ">
        <label for="en-tete-telephone">Téléphone imprimé (facultatif)</label>
        <input id="en-tete-telephone" v-model="modele.telephone" maxlength="40" inputmode="tel" autocomplete="tel">
      </div>
      <div class="champ">
        <label for="en-tete-email">Courriel imprimé (facultatif)</label>
        <input id="en-tete-email" v-model="modele.email" maxlength="200" type="email" autocomplete="email">
      </div>
    </div>
    <p class="aide">Aucune information sur un patient : seulement ce qui s'imprime en haut de chaque feuille.</p>
  </fieldset>
</template>

<style scoped>
.saisie-en-tete { border: 1.5px solid var(--bordure); border-radius: 12px; padding: 12px 16px; margin: 12px 0; display: grid; gap: 2px; }
.saisie-en-tete legend { font-weight: 650; padding: 0 6px; }
.deux { display: grid; gap: 0 12px; grid-template-columns: repeat(auto-fit, minmax(min(100%, 180px), 1fr)); }
</style>
