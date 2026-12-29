<script setup lang="ts">
const route = useRoute()
const { nombre, annonce } = usePanier()
const { utilisateur } = useSession()
const { autorise } = useEquipe()
const texte = ref(String(route.query.q ?? ''))
watch(() => route.query.q, (q) => { texte.value = String(q ?? '') })

let minuterie: ReturnType<typeof setTimeout> | undefined
watch(annonce, (message) => {
  clearTimeout(minuterie)
  if (message) minuterie = setTimeout(() => { annonce.value = '' }, 3500)
})
// Le message ne suit pas la personne d'une page à l'autre.
watch(() => route.path, () => { annonce.value = '' })
const chercher = () => navigateTo({ path: '/recherche', query: texte.value.trim() ? { q: texte.value.trim() } : {} })
</script>

<template>
  <div class="page">
    <CharteBandeauEssai />
    <header class="entete">
      <div class="conteneur entete-contenu">
        <NuxtLink to="/" class="marque">Le marché <strong>Yasal</strong></NuxtLink>
        <form class="recherche" role="search" @submit.prevent="chercher">
          <Picto nom="loupe" />
          <label for="recherche" class="visuellement-cache">Rechercher un produit</label>
          <input id="recherche" v-model="texte" type="search" enterkeyhint="search" placeholder="Rechercher un produit" maxlength="100">
        </form>
        <nav class="acces" aria-label="Navigation principale">
          <NuxtLink to="/compte" class="acces-compte" aria-label="Mon compte"><Picto nom="personne" /></NuxtLink>
          <NuxtLink to="/panier" class="acces-panier" :aria-label="`Panier : ${pluriel(nombre, 'article')}`"><Picto nom="sac" /> <span>{{ nombre }}</span></NuxtLink>
        </nav>
      </div>
    </header>
    <main class="conteneur">
      <slot />
    </main>
    <div class="annonce" role="status">
      <p v-if="annonce">{{ annonce }} <NuxtLink to="/panier">Voir le panier</NuxtLink></p>
    </div>
    <footer class="pied">
      <div class="conteneur pied-contenu">
        <p><strong>Yasal Santé, la santé se partage</strong></p>
        <nav class="pages" aria-label="Autres pages">
          <NuxtLink to="/commandes">Mes commandes</NuxtLink>
          <NuxtLink to="/vendeur">Espace vendeur</NuxtLink>
          <NuxtLink v-if="utilisateur && autorise" to="/equipe">Équipe</NuxtLink>
          <NuxtLink to="/regles">Règles de vente</NuxtLink>
          <NuxtLink to="/confidentialite">Vos données</NuxtLink>
        </nav>
        <p class="note">Chaque boutique vend et livre ses propres produits. Aucun médicament n'est vendu ici : demandez à votre pharmacie.</p>
        <CharteOutils ici="marche" />
        <CharteSignature nom="Le marché" />
      </div>
    </footer>
  </div>
</template>

<style scoped>
.page { min-height: 100vh; display: flex; flex-direction: column; }
main { flex: 1; padding-top: 18px; padding-bottom: 48px; }
.entete { background: var(--surface); border-bottom: 1px solid var(--bordure); position: sticky; top: 0; z-index: 10; }
.entete-contenu { display: grid; grid-template-columns: 1fr auto; gap: 10px 12px; align-items: center; padding-block: 10px; }
.marque { font-family: var(--police-titres); font-size: 1.35rem; letter-spacing: -0.02em; color: var(--texte-doux); text-decoration: none; white-space: nowrap; }
.marque strong { color: var(--primaire); }
.recherche { grid-column: 1 / -1; grid-row: 2; position: relative; }
.recherche svg { position: absolute; left: 14px; top: 14px; color: var(--texte-doux); pointer-events: none; }
.recherche input { width: 100%; height: 48px; padding: 0 12px 0 44px; border: 1px solid var(--contour); border-radius: 10px; background: #fff; font: inherit; color: inherit; }
.acces { display: flex; gap: 8px; }
.acces a { min-height: 48px; display: inline-flex; align-items: center; justify-content: center; border-radius: 10px; text-decoration: none; }
.acces-compte { width: 48px; background: var(--primaire-clair); color: var(--primaire); }
.acces-panier { gap: 8px; padding: 0 16px; background: var(--primaire); color: #fff; font-weight: 700; }
/* En haut : en bas, le message cachait le prix et les boutons du panier. */
.annonce { position: fixed; inset: 12px 12px auto; z-index: 20; display: grid; justify-items: center; pointer-events: none; }
.annonce p { margin: 0; padding: 8px 14px; border-radius: 10px; font-size: 0.95rem; background: var(--nuit-profond); color: #fff; pointer-events: auto; box-shadow: 0 6px 24px rgb(20 25 57 / 0.3); }
.annonce a { color: var(--jaune); font-weight: 700; margin-left: 6px; }
.pied { background: var(--nuit-profond); color: #fff; padding: 26px 0 14px; }
.pied p { margin: 0; }
.pages { display: flex; flex-wrap: wrap; gap: 0 18px; margin: 6px 0; }
.pages a { color: #fff; min-height: 44px; display: inline-flex; align-items: center; }
.note { color: #c5c9e6; font-size: 0.9rem; }
@media (min-width: 760px) {
  .entete-contenu { grid-template-columns: auto minmax(0, 1fr) auto; gap: 24px; }
  .recherche { grid-column: auto; grid-row: auto; }
  main { padding-top: 26px; }
}
@media (max-width: 350px) { .marque { font-size: 1.15rem; } }
</style>
