<script setup lang="ts">
import type { Commande, PartCommande, StatutCommande } from '~/types/marche'

// Une commande, boutique par boutique : chacune prépare et remet la sienne.
const props = defineProps<{ commande: Commande, envoi?: boolean }>()
const emit = defineEmits<{ annuler: [part: PartCommande] }>()
const aConfirmer = ref('')
const etapes = computed(() => [
  { statut: 'recue', nom: 'Reçue' },
  { statut: 'prete', nom: props.commande.mode === 'livraison' ? 'Prête à livrer' : 'Prête à retirer' },
  { statut: 'remise', nom: 'Remise' },
])
const rang = (s: StatutCommande) => etapes.value.findIndex(e => e.statut === s)
function confirmer(part: PartCommande) {
  aConfirmer.value = ''
  emit('annuler', part)
}
</script>

<template>
  <div class="pile">
    <section v-for="part in commande.parts" :key="part.id" class="carte bloc" :aria-label="part.boutique.nom">
      <h2>{{ part.boutique.nom }}</h2>
      <p v-if="part.statut === 'annulee'" class="alerte alerte-erreur etat">Annulée. {{ part.motif }}</p>
      <ol v-else class="liste-nue etapes" aria-label="Avancement">
        <li v-for="(e, i) in etapes" :key="e.statut" :class="{ faite: i <= rang(part.statut) }" :aria-current="i === rang(part.statut) ? 'step' : undefined">{{ e.nom }}</li>
      </ol>
      <ul class="liste-nue lignes">
        <li v-for="(l, i) in part.lignes" :key="i">
          <span>{{ l.quantite }} × {{ l.nom }}<small v-if="l.choix"> ({{ l.choix }})</small></span>
          <span class="prix">{{ prixF(l.prix_unitaire * l.quantite) }}</span>
        </li>
        <li v-if="part.frais_livraison"><span>Livraison</span><span class="prix">{{ prixF(part.frais_livraison) }}</span></li>
      </ul>
      <template v-if="part.statut !== 'annulee'">
        <p class="aide contact">
          <template v-if="commande.mode === 'retrait'">À retirer : {{ [part.boutique.adresse, part.boutique.quartier].filter(Boolean).join(', ') }}<template v-if="part.boutique.horaires"> ({{ part.boutique.horaires }})</template>. </template>
          <template v-else-if="part.boutique.delai_livraison">Livré en {{ part.boutique.delai_livraison }}. </template>
        </p>
        <div class="boutons">
          <a v-if="part.boutique.telephone" :href="`tel:${part.boutique.telephone}`" class="bouton bouton-secondaire">Appeler {{ formaterTelephone(part.boutique.telephone) }}</a>
          <template v-if="part.statut === 'recue'">
            <button v-if="aConfirmer !== part.id" type="button" class="bouton bouton-discret danger" @click="aConfirmer = part.id">Annuler</button>
            <template v-else>
              <button type="button" class="bouton bouton-discret danger" :disabled="envoi" @click="confirmer(part)">Oui, annuler</button>
              <button type="button" class="bouton bouton-discret" @click="aConfirmer = ''">Garder</button>
            </template>
          </template>
        </div>
      </template>
    </section>
  </div>
</template>

<style scoped>
h2 { font-size: 1.2rem; margin-bottom: 12px; }
.etat { margin: 0 0 12px; }
.etapes { display: grid; grid-template-columns: repeat(3, 1fr); gap: 6px; margin-bottom: 14px; }
.etapes li { border-top: 5px solid var(--bordure); padding-top: 6px; font-size: 0.88rem; color: var(--texte-doux); }
.etapes .faite { border-color: var(--jaune); color: var(--texte); font-weight: 650; }
.lignes li { display: flex; justify-content: space-between; gap: 12px; padding: 6px 0; }
.lignes li span:first-child { min-width: 0; overflow-wrap: anywhere; }
.lignes .prix { white-space: nowrap; }
.contact { margin: 8px 0 12px; }
</style>
