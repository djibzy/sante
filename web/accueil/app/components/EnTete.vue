<script setup lang="ts">
const { boutique } = useEspaces()
const ouvert = ref(false)
const { sessionOuverte, utilisateur } = useSession()
const reconnu = ref(false)
const connecte = computed(() => reconnu.value || !!utilisateur.value)
onMounted(async () => { reconnu.value = await sessionOuverte() })
const LIENS = [
  { nom: 'Trouver un soin', ancre: '/#annuaire' },
  { nom: 'Se former', ancre: '/#formation' },
  { nom: 'S\'informer', ancre: '/#informer' },
  { nom: 'Nos services', ancre: '/#services' },
]
</script>

<template>
  <header class="entete">
    <div class="conteneur barre">
      <a href="/" class="logo"><img src="/marque/yasal-sante.png" alt="Yasal Santé, accueil" width="138" height="41"></a>
      <nav id="menu" :class="{ ouvert }" aria-label="Navigation principale" @keydown.esc="ouvert = false">
        <a v-for="l in LIENS" :key="l.ancre" :href="l.ancre" @click="ouvert = false">{{ l.nom }}</a>
      </nav>
      <a :href="boutique(connecte ? '/mon-compte' : '/connexion?retour=/mon-compte')" class="bouton bouton-secondaire connexion" data-porte="compte">{{ connecte ? 'Mon compte' : 'Se connecter' }}</a>
      <button type="button" class="menu" :aria-expanded="ouvert" aria-controls="menu" :aria-label="ouvert ? 'Fermer le menu' : 'Ouvrir le menu'" @click="ouvert = !ouvert">
        <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><path :d="ouvert ? 'M6 6l12 12M18 6L6 18' : 'M4 8h16M4 16h16'" /></svg>
      </button>
    </div>
  </header>
</template>

<style scoped>
.barre { position: relative; display: flex; align-items: center; gap: 10px; min-height: 76px; }
.logo { margin-right: auto; }
.logo img { width: 138px; height: auto; }
nav { display: flex; gap: 26px; margin-right: auto; }
nav a { color: var(--texte); font-weight: 650; text-decoration: none; padding: 10px 0; }
nav a:hover { text-decoration: underline; }
.entete .connexion { min-height: 44px; padding: 0 1.1em; }
.menu { display: none; width: 44px; height: 44px; place-items: center; border: 0; border-radius: 999px; background: var(--sable); color: var(--texte); cursor: pointer; }
@media (max-width: 820px) {
  .menu { display: grid; }
  nav { display: none; }
  nav.ouvert {
    position: absolute; z-index: 5; inset: 100% 0 auto; display: grid; gap: 0; margin: 0;
    padding: 4px 18px 14px; background: var(--coton); border-bottom: 1px solid var(--bordure);
    box-shadow: 0 18px 30px rgb(29 26 23 / 0.16);
  }
  nav.ouvert a { padding: 14px 0; border-top: 1px solid var(--bordure); }
  nav.ouvert a:first-child { border-top: 0; }
}
@media (max-width: 350px) { .logo img { width: 104px; } }
</style>
