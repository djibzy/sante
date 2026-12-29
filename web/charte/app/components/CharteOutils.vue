<script setup lang="ts">
// Les autres outils de Yasal Santé, au bas de chaque site : un seul compte ouvre tout. Prend les
// couleurs du pied de page qui le porte.
import type { Outil } from '../composables/useOutils'

const props = defineProps<{ ici?: Outil }>()
const { outils, racine } = useOutils()
const adresseEcrire = computed(() => (props.ici && racine ? `${racine}/ecrire` : ''))
const { utilisateur } = useSession()
const { etat: simulation } = useSimulation()
const gestion = computed(() => racine && !simulation.value && utilisateur.value?.roles.length ? `${racine}/gestion` : '')
// « Voir comme » : proposé à qui gère un outil ; le service Comptes vérifie le droit.
const gestionnaire = computed(() => !simulation.value && !!utilisateur.value?.roles.some(r => r === 'admin' || /:(admin|proprietaire)$/.test(r)))
const annuaireOuvert = useAnnuaireOuvert()
const autres = computed(() => outils.filter(o => o.cle !== props.ici && (o.cle !== 'annuaire' || annuaireOuvert.value)))
</script>

<template>
  <nav v-if="autres.length" class="outils-yasal" aria-label="Les autres outils de Yasal Santé">
    <p>Un seul compte pour tous nos outils</p>
    <ul>
      <li v-for="o in autres" :key="o.cle"><a :href="o.url"><strong>{{ o.nom }}</strong> <span>{{ o.pour }}</span></a></li>
    </ul>
    <p v-if="adresseEcrire" class="ecrire"><a :href="adresseEcrire"><strong>Écrire à l'équipe</strong> <span>Et lire la réponse sur le site, avec ou sans compte</span></a></p>
    <p v-if="gestion" class="voir-comme"><a :href="gestion"><strong>Espace de gestion</strong> <span>Équipe : accords, tâches et brouillons</span></a></p>
    <p v-if="gestionnaire" class="voir-comme"><a :href="`${racine}/simulation`"><strong>Voir comme un autre utilisateur</strong> <span>Essayer chaque outil sans rien changer</span></a></p>
  </nav>
</template>

<style scoped>
.outils-yasal { margin: 20px 0 0; }
.outils-yasal p { margin: 0 0 8px; font-weight: 700; }
.outils-yasal .voir-comme { margin: 8px 0 0; font-weight: 400; }
.outils-yasal ul { list-style: none; margin: 0; padding: 0; display: grid; gap: 4px 20px; grid-template-columns: repeat(auto-fit, minmax(min(100%, 230px), 1fr)); }
.outils-yasal a { display: grid; align-content: center; min-height: 48px; color: inherit; text-decoration: none; }
.outils-yasal strong { text-decoration: underline; text-decoration-thickness: 1px; text-underline-offset: 3px; }
.outils-yasal a:hover strong { text-decoration-thickness: 2px; }
.outils-yasal .ecrire { margin: 10px 0 0; font-weight: 400; }
.outils-yasal span { font-size: 0.88rem; opacity: 0.85; }
</style>
