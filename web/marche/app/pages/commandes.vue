<script setup lang="ts">
import type { Commande } from '~/types/marche'

// Les commandes du compte, et celles passées sans compte sur ce téléphone.
useSeoMeta({ title: 'Mes commandes', robots: 'noindex' })
const { suivis, restaurer } = usePanier()
const { utilisateur, attendre } = useSession()
const { appeler } = useApiMarche()
const siennes = ref<Commande[]>([])
const { erreur, charge, ouvrir } = useActions(async () => {
  siennes.value = utilisateur.value ? await appeler<Commande[]>('/api/v1/mes-commandes') : []
})
onMounted(async () => {
  restaurer()
  await attendre()
  await ouvrir()
})
const autres = computed(() => suivis.value.filter(s => !siennes.value.some(c => c.reference === s.reference)))
const ETATS = { recue: 'en préparation', prete: 'prête', remise: 'remise', annulee: 'annulée' }
</script>

<template>
  <div class="etroit">
    <h1>Mes commandes</h1>
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <p v-if="!charge && !erreur" class="aide" role="status">Chargement…</p>
    <template v-else>
      <ul class="liste-nue pile">
        <li v-for="c in siennes" :key="c.reference">
          <NuxtLink :to="`/suivi/${c.reference}`" class="carte bloc commande">
            <strong>{{ c.reference }}</strong><span class="prix">{{ prixF(c.total) }}</span>
            <span class="aide">{{ formaterDateHeure(c.cree_le) }}<template v-for="p in c.parts" :key="p.id"><br>{{ p.boutique.nom }} : {{ ETATS[p.statut] }}</template></span>
          </NuxtLink>
        </li>
        <li v-for="s in autres" :key="s.reference">
          <NuxtLink :to="`/suivi/${s.reference}`" class="carte bloc commande">
            <strong>{{ s.reference }}</strong><span>Suivre</span>
            <span class="aide">{{ formaterDateHeure(s.cree_le) }}</span>
          </NuxtLink>
        </li>
      </ul>
      <div v-if="!siennes.length && !autres.length" class="carte vide">
        <p>Aucune commande sur ce téléphone.</p>
        <NuxtLink to="/recherche" class="bouton">Voir les produits</NuxtLink>
      </div>
      <p v-if="!utilisateur" class="bas"><NuxtLink to="/connexion?retour=/commandes">Me connecter pour voir les commandes de mon compte</NuxtLink></p>
    </template>
  </div>
</template>

<style scoped>
.commande { display: grid; grid-template-columns: 1fr auto; gap: 4px 12px; text-decoration: none; color: var(--texte); }
.commande .aide { grid-column: 1 / -1; }
</style>
