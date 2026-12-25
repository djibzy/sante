<script setup lang="ts">
const description = 'Trouver un soin, se former, comprendre sa santé : Yasal Santé, à Bamako, pour les familles, pour les étudiants et pour ceux qui soignent.'
const adresse = useRuntimeConfig().public.siteAccueil
useSeoMeta({
  title: 'Yasal Santé, Bamako',
  description,
  ogTitle: 'Yasal Santé',
  ogDescription: description,
  ogType: 'website',
  ...(adresse ? { ogUrl: adresse, ogImage: `${adresse}/apercu.jpg`, twitterCard: 'summary_large_image' as const } : {}),
})
const { boutique, formation } = useEspaces()
const REVISION = [
  { titre: 'Exercices et quiz', texte: 'Relus par un professionnel de santé.' },
  { titre: 'Examens blancs', texte: 'Toute la copie, en temps limité.' },
  { titre: 'Classement', texte: 'Entre étudiants de la même promotion.' },
]
// Quelle porte sert le plus ? Un nombre par jour et par porte, rien sur la personne.
const { compterPassage } = usePassages()
onMounted(() => compterPassage('page', 'accueil'))
function compter(evenement: MouseEvent) {
  const porte = (evenement.target as Element).closest<HTMLElement>('[data-porte]')?.dataset.porte
  if (porte) compterPassage('porte', porte)
}
const annee = new Date().getFullYear()
</script>

<template>
  <div @click.capture="compter">
    <CharteBandeauEssai />
    <EnTete />
    <main>
      <section class="ouverture sur-fonce" aria-labelledby="titre-page">
        <div class="conteneur promesse">
          <h1 id="titre-page"><span>Trouver un soin,</span> <span>se former,</span><br>comprendre sa santé</h1>
          <p>Yasal Santé, à Bamako : pour les familles, pour les étudiants et pour ceux qui soignent.</p>
        </div>
        <LesPortes />
      </section>

      <section id="formation" class="bande formation" aria-labelledby="titre-formation">
        <div class="conteneur deux">
          <div>
            <h2 id="titre-formation">Réviser avec sa promotion, avant les examens</h2>
            <p>L'espace Formation est ouvert aux étudiants des écoles de santé. Les formations pour soignants et les webinaires arrivent ensuite.</p>
            <a :href="formation()" class="bouton bouton-banco" data-porte="former">Entrer dans Formation</a>
          </div>
          <ul>
            <li v-for="r in REVISION" :key="r.titre"><strong>{{ r.titre }}</strong>{{ r.texte }}</li>
          </ul>
        </div>
      </section>

      <NosAffiches />
      <InscrireCentre />
      <NosServices />
      <UnSeulCompte />
    </main>
    <footer class="pied sur-fonce">
      <div class="conteneur">
        <img src="/marque/yasal-sante-blanc.png" alt="Yasal Santé" width="138" height="41">
        <nav aria-label="Pied de page">
          <a :href="boutique('/contact')">Nous écrire</a>
          <a :href="boutique('/mentions-legales')">Mentions légales</a>
          <a :href="boutique('/confidentialite')">Confidentialité</a>
        </nav>
        <span>© {{ annee }} Yasal Santé, Bamako, Mali</span>
      </div>
    </footer>
  </div>
</template>

<style scoped>
/* Deux pans de lumière en travers du vert, comme sur un mur de cour. */
.ouverture {
  overflow: hidden; color: #fff;
  background: linear-gradient(115deg, #1d8a55 0 26%, transparent 26% 48%, #1d8a55 48% 64%, transparent 64%) var(--primaire);
}
.promesse { padding-block: clamp(26px, 3.6vw, 52px) clamp(16px, 2.4vw, 36px); }
h1 { font-size: clamp(1.95rem, 5vw, 4rem); line-height: 1.03; }
h1 span { white-space: nowrap; }
.promesse p { max-width: 52ch; margin-top: 16px; font-size: clamp(1.06rem, 1.5vw, 1.19rem); }

.formation { background: #fbdca3; }
.formation p { max-width: 46ch; margin: 18px 0 26px; font-size: 1.12rem; }
.bouton-banco { background: var(--banco); }
.bouton-banco:hover { background: #3a342e; }
ul { margin: 0; padding: 0; list-style: none; }
li { padding: 14px 0; border-top: 2px dashed #b86f00; }
li strong { display: block; font-size: 1.12rem; }

.pied { background: var(--banco); color: #d9cfc2; padding: 40px 0 48px; }
.pied .conteneur { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 16px 48px; }
.pied img { width: 138px; height: auto; }
.pied nav { display: flex; flex-wrap: wrap; gap: 0 26px; }
.pied a { display: inline-flex; align-items: center; min-height: 44px; color: var(--or-clair); }
</style>
