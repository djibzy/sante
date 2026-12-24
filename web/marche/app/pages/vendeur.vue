<script setup lang="ts">
import type { BoutiqueVendeur } from '~/types/marche'

// L'espace du vendeur : demander sa boutique, puis préparer les commandes et tenir ses produits.
// L'équipe du marché y ouvre aussi la boutique d'un vendeur (?boutique=…) pour l'aider.
useSeoMeta({ title: 'Espace vendeur', robots: 'noindex' })
const route = useRoute()
const { autorise } = useEquipe()
const { appeler } = useApiMarche()
const boutiques = ref<BoutiqueVendeur[]>([])
const choisie = ref('')
const onglet = ref<'commandes' | 'produits' | 'ventes' | 'boutique'>('commandes')
const nouvelle = ref(false)
const { erreur, charge, ouvrir } = useActions(async () => {
  boutiques.value = await appeler<BoutiqueVendeur[]>('/api/v1/vendeur/boutiques')
  const demandee = String(route.query.boutique ?? '')
  if (demandee && autorise.value && !boutiques.value.some(b => b.id === demandee)) {
    const toutes = await appeler<BoutiqueVendeur[]>('/api/v1/equipe/boutiques')
    boutiques.value.push(...toutes.filter(b => b.id === demandee))
  }
  if (!boutiques.value.some(b => b.id === choisie.value)) {
    choisie.value = boutiques.value.find(b => b.id === demandee)?.id ?? boutiques.value[0]?.id ?? ''
  }
})
const boutique = computed(() => boutiques.value.find(b => b.id === choisie.value))
async function creee(b: BoutiqueVendeur) {
  nouvelle.value = false
  choisie.value = b.id
  onglet.value = 'produits'
  await ouvrir()
}
const ETATS: Record<string, string> = {
  en_attente: 'L\'équipe regarde votre demande. Préparez déjà vos produits : elle les relit aussi avant la vente.',
  suspendue: 'Votre boutique est suspendue.',
  refusee: 'Votre demande n\'est pas acceptée.',
  fermee: 'Cette boutique est fermée.',
}
</script>

<template>
  <AccesCompte titre="Espace vendeur" invitation="Pour vendre à la communauté, connectez-vous ou créez votre compte. C'est gratuit." @pret="ouvrir">
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }} <button type="button" class="bouton bouton-discret" @click="ouvrir">Réessayer</button></div>
    <p v-if="!charge && !erreur" class="aide" role="status">Chargement…</p>
    <template v-else-if="charge">
      <div v-if="!boutique || nouvelle" class="etroit">
        <h1>Ouvrir ma boutique</h1>
        <p>Remplissez cette fiche. L'équipe Yasal Santé la vérifie, puis vous ouvre la vente.</p>
        <FormulaireBoutique @enregistree="creee" />
        <button v-if="boutique" type="button" class="bouton bouton-discret" @click="nouvelle = false">Annuler</button>
      </div>
      <template v-else>
        <div class="titre-section">
          <div>
            <p class="aide surtitre">Espace vendeur</p>
            <h1>{{ boutique.nom }}</h1>
          </div>
          <NuxtLink v-if="boutique.statut === 'ouverte' && !boutique.en_pause" :to="`/boutiques/${boutique.slug}`">Voir ma boutique</NuxtLink>
        </div>
        <div v-if="boutiques.length > 1" class="choix" role="group" aria-label="Mes boutiques">
          <button v-for="b in boutiques" :key="b.id" type="button" :aria-pressed="b.id === choisie" @click="choisie = b.id">{{ b.nom }}</button>
        </div>
        <p v-if="ETATS[boutique.statut]" class="alerte alerte-info etat" role="status">{{ ETATS[boutique.statut] }} {{ boutique.motif }}</p>
        <p v-else-if="boutique.en_pause" class="alerte alerte-info etat" role="status">Votre boutique est en pause : les clients ne la voient pas.</p>
        <div class="choix onglets" role="group" aria-label="Rubriques">
          <button type="button" :aria-pressed="onglet === 'commandes'" @click="onglet = 'commandes'">Commandes<template v-if="boutique.a_preparer"> ({{ boutique.a_preparer }})</template></button>
          <button type="button" :aria-pressed="onglet === 'produits'" @click="onglet = 'produits'">Mes produits</button>
          <button type="button" :aria-pressed="onglet === 'ventes'" @click="onglet = 'ventes'">Mes ventes</button>
          <button type="button" :aria-pressed="onglet === 'boutique'" @click="onglet = 'boutique'">Ma boutique</button>
        </div>
        <VendeurCommandes v-if="onglet === 'commandes'" :key="`c${boutique.id}`" :boutique="boutique" @change="ouvrir" />
        <VendeurProduits v-else-if="onglet === 'produits'" :key="`p${boutique.id}`" :boutique="boutique" />
        <VendeurVentes v-else-if="onglet === 'ventes'" :key="`v${boutique.id}`" :boutique="boutique" />
        <div v-else class="etroit">
          <FormulaireBoutique :key="`f${boutique.id}`" :boutique="boutique" @enregistree="ouvrir" />
          <button v-if="boutiques.length < 3" type="button" class="bouton bouton-discret" @click="nouvelle = true">Demander une autre boutique</button>
        </div>
      </template>
    </template>
  </AccesCompte>
</template>

<style scoped>
.surtitre { margin: 0; }
h1 { margin-bottom: 0; overflow-wrap: anywhere; }
.etroit h1 { margin-bottom: 8px; }
.etat { margin: 14px 0 0; }
.onglets { margin: 16px 0 20px; }
</style>
