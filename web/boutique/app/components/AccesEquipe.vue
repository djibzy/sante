<script setup lang="ts">
// Enveloppe des écrans de l'équipe : attend la session, puis affiche le contenu ou l'invitation.
const props = withDefaults(defineProps<{ roles?: string[] }>(), { roles: () => ['boutique:admin'] })
const route = useRoute()
const secondCodeExige = useSecondCodeExige()
const { verifie, autorise, utilisateur, estGestionnaire } = useEquipe(props.roles)

const GROUPES = [
  { nom: 'Aujourd\'hui', liens: [{ nom: 'Ce qui attend', lien: '/gestion/tableau-de-bord' }] },
  {
    nom: 'Commandes',
    liens: [
      { nom: 'Commandes', lien: '/gestion' }, { nom: 'Livraisons', lien: '/gestion/livraisons' },
      { nom: 'Atelier', lien: '/atelier' },
    ],
  },
  {
    nom: 'Catalogue',
    liens: [
      { nom: 'Produits', lien: '/gestion/catalogue' }, { nom: 'Stock', lien: '/gestion/stock' },
      { nom: 'Tenues proposées', lien: '/gestion/tenues' }, { nom: 'Codes promo', lien: '/gestion/codes-promo' },
      { nom: 'Avis', lien: '/gestion/avis' },
    ],
  },
  { nom: 'Équipe', liens: [{ nom: 'Équipe et partenaires', lien: '/gestion/equipe' }] },
]
// La partie ouverte : celle dont un lien mène à la page (le catalogue garde ses sous-pages).
const groupe = computed(() => {
  const ici = route.path.replace(/\/$/, '') || '/'
  const touche = (lien: string) => ici === lien || (lien !== '/gestion' && ici.startsWith(`${lien}/`))
  return GROUPES.find(g => g.liens.some(l => touche(l.lien))) ?? null
})
</script>

<template>
  <p v-if="!verifie" class="aide">Chargement…</p>
  <template v-else-if="autorise">
    <!-- L'API a refusé faute de second code : il s'active ici, puis l'écran se rouvre. -->
    <CharteSecondCodeExige v-if="secondCodeExige" />
    <template v-else>
      <!-- Quatre parties pour la gestion ; l'atelier n'a que son écran, sans menu. -->
      <template v-if="estGestionnaire">
        <nav class="navigation-equipe" aria-label="Espace de l'équipe">
          <NuxtLink v-for="g in GROUPES" :key="g.nom" :to="g.liens[0]!.lien" :class="{ actif: g === groupe }">{{ g.nom }}</NuxtLink>
        </nav>
        <nav v-if="groupe && groupe.liens.length > 1" class="sous-navigation" :aria-label="groupe.nom">
          <NuxtLink v-for="l in groupe.liens" :key="l.lien" :to="l.lien">{{ l.nom }}</NuxtLink>
        </nav>
      </template>
      <slot />
    </template>
  </template>
  <div v-else class="carte refus">
    <h1>Espace de l'équipe Bibou</h1>
    <p v-if="utilisateur">Ce compte n'a pas accès à cet écran.</p>
    <p v-else>Connectez-vous avec un compte de l'équipe.</p>
    <NuxtLink v-if="!utilisateur" :to="{ path: '/connexion', query: { retour: route.fullPath } }" class="bouton">Se connecter</NuxtLink>
  </div>
</template>

<style scoped>
.refus { padding: 24px; max-width: 520px; display: grid; justify-items: start; gap: 4px; }
.navigation-equipe { display: flex; gap: 4px; margin-bottom: 16px; border-bottom: 1px solid var(--bordure); overflow-x: auto; }
.navigation-equipe a {
  padding: 10px 14px; font-weight: 650; color: var(--texte-doux); text-decoration: none; white-space: nowrap;
  border-bottom: 3px solid transparent; margin-bottom: -1px;
}
.navigation-equipe a.actif { color: var(--primaire); border-bottom-color: var(--primaire); }
.sous-navigation { display: flex; gap: 6px; flex-wrap: wrap; margin: -6px 0 16px; }
.sous-navigation a {
  padding: 6px 12px; border-radius: 999px; border: 1.5px solid var(--bordure); font-weight: 600;
  color: var(--texte); text-decoration: none; white-space: nowrap;
}
.sous-navigation a.router-link-exact-active { background: var(--primaire); border-color: var(--primaire); color: #fff; }
</style>
