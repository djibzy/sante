<script setup lang="ts">
// En-tête : les liens dépendent du rôle donné dans Campagnes (l'API vérifie chaque droit).
const { utilisateur, deconnexion } = useSession()
const { moi, charger, coordonne, pilote } = useMoi()
const { nonLus, suivre, arreter } = useMessagerie()
// La pastille des messages ne se relève que pour un compte qui a un rôle dans Campagnes.
watch(() => moi.value?.role, (role) => (role && !moi.value?.second_facteur_manquant ? suivre() : arreter()), { immediate: true })

// Connexion, déconnexion ou changement de compte : mon contexte est relu.
onMounted(() => charger())
watch(() => utilisateur.value?.id, () => charger(true))

// Se déconnecter se demande en deux temps : un appui par erreur ne ferme pas la session.
const confirmeSortie = ref(false)
const route = useRoute()
const menuPlus = ref<HTMLDetailsElement | null>(null)
watch(() => route.fullPath, () => {
  confirmeSortie.value = false
  if (menuPlus.value) menuPlus.value.open = false
})

async function sortir() {
  confirmeSortie.value = false
  // Se déconnecter soi-même, c'est quitter ce poste : les copies de reprise n'y restent pas.
  oublierLesBrouillons()
  await deconnexion()
  await charger(true)
  await navigateTo('/')
}
</script>

<template>
  <div class="page">
    <CharteBandeauEssai />
    <header class="entete">
      <div class="conteneur entete-contenu">
        <NuxtLink to="/" class="marque">
          <CharteLogo nom="Yasal Campagnes" sous-titre="Sensibilisation, bénévoles, partenaires" />
        </NuxtLink>
        <nav class="liens" aria-label="Navigation principale">
          <template v-if="coordonne">
            <NuxtLink to="/campagnes" class="dans-la-barre">Campagnes</NuxtLink>
            <NuxtLink to="/annuaire" class="dans-la-barre">Bénévoles</NuxtLink>
          </template>
          <template v-else-if="moi?.role === 'benevole'">
            <!-- Un bénévole a trois pages : Aujourd'hui, Messages, Moi (son compte s'ouvre depuis Moi). -->
            <NuxtLink to="/benevole/aujourdhui" class="dans-la-barre">Aujourd'hui</NuxtLink>
          </template>
          <NuxtLink v-else-if="moi?.role === 'partenaire'" to="/partenaire" class="dans-la-barre">Espace partenaire</NuxtLink>
          <NuxtLink v-else-if="utilisateur" to="/demande">Ma demande</NuxtLink>
          <NuxtLink v-if="moi?.role" to="/messages" class="lien-messages dans-la-barre">
            Messages<span v-if="nonLus" class="pastille-messages" :aria-label="`${nonLus} à lire`">{{ nonLus > 99 ? '99+' : nonLus }}</span>
          </NuxtLink>
          <NuxtLink v-if="moi?.role === 'benevole'" to="/benevole" class="dans-la-barre" exact-active-class="router-link-active">Moi</NuxtLink>
          <details v-if="coordonne" ref="menuPlus" class="plus">
            <summary>Plus</summary>
            <div class="menu-plus">
              <NuxtLink v-if="moi?.gere_les_acces" to="/acces">Accès</NuxtLink>
              <NuxtLink v-if="pilote" to="/structures">Structures</NuxtLink>
              <NuxtLink to="/journees">Journées mondiales</NuxtLink>
              <NuxtLink v-if="moi?.role === 'proprietaire'" to="/journal">Journal</NuxtLink>
              <NuxtLink v-if="moi?.casquette_benevole" to="/benevole/aujourdhui">Mes missions de bénévole</NuxtLink>
            </div>
          </details>
          <NuxtLink v-if="utilisateur && moi?.role !== 'benevole'" to="/compte" :class="{ 'dans-la-barre': moi?.role }">Mon compte</NuxtLink>
          <span v-if="utilisateur" class="deconnexion" :class="{ 'hors-telephone': moi?.role === 'benevole' && !['/benevole', '/compte'].includes(route.path) }">
            <button v-if="!confirmeSortie" type="button" class="sortie" @click="confirmeSortie = true">Se déconnecter</button>
            <span v-else class="confirmer-sortie" role="alert">
              <span class="question-sortie">Vous déconnecter ?</span>
              <button type="button" class="bouton bouton-danger bouton-petit" @click="sortir">Oui, me déconnecter</button>
              <button type="button" class="sortie" @click="confirmeSortie = false">Non</button>
            </span>
          </span>
          <NuxtLink v-else to="/connexion">Se connecter</NuxtLink>
        </nav>
      </div>
      <div class="conteneur"><div class="fil-couture" aria-hidden="true" /></div>
    </header>
    <main>
      <slot />
    </main>
    <ChartePied nom="Yasal Campagnes" ici="campagnes" sombre>
      <p>
        Aucune donnée de santé n'est demandée ni gardée, pour personne.
        <NuxtLink to="/confidentialite">Ce que l'outil garde sur vous</NuxtLink>.
      </p>
    </ChartePied>
    <BarreOnglets />
  </div>
</template>

<style scoped>
.page { min-height: 100vh; display: flex; flex-direction: column; }
main { flex: 1; padding: 24px 0 8px; }
.entete { background: var(--coton); position: sticky; top: 0; z-index: 10; }
.entete .fil-couture { opacity: 0.8; }
.entete-contenu { display: flex; align-items: center; justify-content: space-between; gap: 6px 12px; min-height: 64px; flex-wrap: wrap; padding-block: 8px; }
.marque { text-decoration: none; }
.liens { display: flex; gap: 2px; flex-wrap: wrap; align-items: center; }
.liens a, .sortie { padding: 8px 10px; border-radius: 8px; font: inherit; font-weight: 650; text-decoration: none; color: var(--texte); background: none; border: 0; cursor: pointer; }
.plus { position: relative; }
.plus summary { padding: 8px 10px; border-radius: 8px; font-weight: 650; cursor: pointer; }
.plus summary:hover { background: var(--primaire-clair); color: var(--primaire-fonce); }
.menu-plus { position: absolute; right: 0; top: 100%; z-index: 20; display: grid; min-width: 220px; padding: 6px; border: 1px solid var(--bordure); border-radius: 12px; background: var(--surface); box-shadow: var(--ombre); }
.menu-plus a { min-height: 44px; display: flex; align-items: center; }
.deconnexion { display: contents; }
.confirmer-sortie { display: inline-flex; flex-wrap: wrap; align-items: center; gap: 4px 6px; padding-left: 6px; }
.question-sortie { font-weight: 650; }
.liens a:hover, .sortie:hover { background: var(--primaire-clair); color: var(--primaire-fonce); }
.liens a.router-link-active { color: var(--primaire-fonce); text-decoration: underline dashed var(--or-du-mali) 2px; text-underline-offset: 8px; }
/* Pied de page : banco, bordure bogolan, liens en or clair (8,6:1). */
.page .pied {
  --texte: var(--coton); --texte-doux: #cfc5b6; --bordure: #3a342e;
  --primaire: var(--or-clair); --primaire-fonce: var(--or-clair); --primaire-clair: #2e2924;
  padding-top: 22px; border-top: 0; background: var(--banco); color: var(--coton);
}
.page .pied::before { content: ''; display: block; height: 14px; max-width: 1088px; margin: 0 auto 2rem; background: var(--motif-bogolan) repeat-x left center; }
.sortie { color: var(--texte-doux); font-weight: 500; }
.lien-messages { display: inline-flex; align-items: center; gap: 6px; }
.pastille-messages { min-width: 20px; height: 20px; padding: 0 6px; border-radius: 10px; background: var(--accent); color: #fff; font-size: 0.75rem; font-weight: 700; line-height: 20px; text-align: center; }
/* Sur un téléphone, l'en-tête et ses liens tiennent sur plusieurs lignes : il défile avec la
   page au lieu d'en occuper le haut en permanence. */
@media (max-width: 719px) {
  .entete { position: static; }
  /* Déjà dans la barre du bas (BarreOnglets). */
  .liens .dans-la-barre { display: none; }
  /* Le bénévole se déconnecte depuis « Moi » : « Aujourd'hui » garde toute la place. */
  .deconnexion.hors-telephone { display: none; }
}
@media print { .entete, .pied { display: none; } }
</style>
