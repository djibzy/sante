<script setup lang="ts">
import type { Commande, PartCommande, StatutCommande } from '~/types/marche'

// Une commande, boutique par boutique : chacune prépare et remet la sienne.
defineProps<{ commande: Commande, envoi?: boolean }>()
const emit = defineEmits<{ annuler: [part: PartCommande], noter: [part: PartCommande, note: number] }>()
const aConfirmer = ref('')
const etapes = (part: PartCommande): { statut: StatutCommande, nom: string }[] => part.mode === 'livraison'
  ? [{ statut: 'recue', nom: 'Reçue' }, { statut: 'prete', nom: 'Prête' }, { statut: 'en_livraison', nom: 'En route' }, { statut: 'remise', nom: 'Remise' }]
  : [{ statut: 'recue', nom: 'Reçue' }, { statut: 'prete', nom: 'Prête à retirer' }, { statut: 'remise', nom: 'Remise' }]
const rang = (part: PartCommande) => etapes(part).findIndex(e => e.statut === part.statut)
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
      <ol v-else class="liste-nue etapes" :style="{ '--etapes': etapes(part).length }" aria-label="Avancement">
        <li v-for="(e, i) in etapes(part)" :key="e.statut" :class="{ faite: i <= rang(part) }" :aria-current="i === rang(part) ? 'step' : undefined">{{ e.nom }}</li>
      </ol>
      <ul class="liste-nue lignes">
        <li v-for="l in part.lignes" :key="l.id" :class="{ retiree: l.retiree }">
          <span><component :is="l.retiree ? 's' : 'span'">{{ l.quantite }} × {{ l.nom }}<small v-if="l.choix"> ({{ l.choix }})</small></component><small v-if="l.retiree"> Manquait : vous ne le payez pas.</small></span>
          <span v-if="!l.retiree" class="prix">{{ prixF(l.prix_unitaire * l.quantite) }}</span>
        </li>
        <li v-if="part.frais_livraison"><span>Livraison<template v-if="part.zone"> ({{ part.zone }})</template></span><span class="prix">{{ prixF(part.frais_livraison) }}</span></li>
      </ul>
      <template v-if="part.statut !== 'annulee'">
        <p class="aide contact">
          <template v-if="part.mode === 'retrait'">À retirer : {{ [part.boutique.adresse, part.boutique.quartier].filter(Boolean).join(', ') }}<template v-if="texteHoraires(part.boutique)"> ({{ texteHoraires(part.boutique) }})</template>. </template>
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
        <fieldset v-if="part.statut === 'remise'" class="avis">
          <legend>{{ part.note ? 'Votre note' : 'Êtes-vous satisfait de cette boutique ?' }}</legend>
          <button v-for="n in 5" :key="n" type="button" :class="{ pleine: n <= (part.note ?? 0) }" :aria-pressed="part.note === n" :aria-label="`${n} sur 5`" :disabled="envoi" @click="emit('noter', part, n)"><Picto nom="etoile" :taille="26" /></button>
        </fieldset>
      </template>
    </section>
  </div>
</template>

<style scoped>
h2 { font-size: 1.2rem; margin-bottom: 12px; }
.etat { margin: 0 0 12px; }
.etapes { display: grid; grid-template-columns: repeat(var(--etapes), 1fr); gap: 6px; margin-bottom: 14px; }
.etapes li { border-top: 5px solid var(--bordure); padding-top: 6px; font-size: 0.88rem; color: var(--texte-doux); }
.etapes .faite { border-color: var(--jaune); color: var(--texte); font-weight: 650; }
.lignes li { display: flex; justify-content: space-between; gap: 12px; padding: 6px 0; }
.lignes li span:first-child { min-width: 0; overflow-wrap: anywhere; }
.lignes .prix { white-space: nowrap; }
.contact { margin: 8px 0 12px; }
.retiree { color: var(--texte-doux); }
.avis { display: flex; flex-wrap: wrap; border: 0; margin: 14px 0 0; padding: 0; }
.avis legend { font-weight: 650; padding: 0; }
.avis button { width: 48px; height: 48px; display: grid; place-items: center; border: 0; background: none; color: var(--contour); cursor: pointer; }
.avis .pleine { color: var(--accent); }
.avis .pleine :deep(path) { fill: var(--jaune); }
</style>
