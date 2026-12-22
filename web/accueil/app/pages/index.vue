<script setup lang="ts">
import type { Forme } from '~/utils/vetements'

const description = 'Yasal Santé réunit à Bamako une boutique de tenues médicales brodées, un outil de campagnes de sensibilisation et des services pour les métiers de la santé.'
const adresse = useRuntimeConfig().public.siteAccueil
useSeoMeta({
  title: 'Yasal Santé, Bamako',
  description,
  ogTitle: 'Yasal Santé',
  ogDescription: description,
  ogType: 'website',
  ...(adresse ? { ogUrl: adresse, ogImage: `${adresse}/apercu.jpg`, twitterCard: 'summary_large_image' as const } : {}),
})
const { boutique, campagnes, parlerCampagne } = useEspaces()

const METIERS: { nom: string, slug: string, forme: Forme, hex: string }[] = [
  { nom: 'Infirmier', slug: 'infirmier', forme: 'tunique', hex: '#1f4fa8' },
  { nom: 'Sage-femme', slug: 'sage-femme', forme: 'tunique', hex: '#e58fa5' },
  { nom: 'Médecin', slug: 'medecin', forme: 'blouse', hex: '#ffffff' },
  { nom: 'Pharmacie', slug: 'pharmacie', forme: 'blouse', hex: '#9fd8c8' },
  { nom: 'Laboratoire', slug: 'laboratoire', forme: 'blouse', hex: '#9fc9ea' },
  { nom: 'Aide-soignant', slug: 'aide-soignant', forme: 'tunique', hex: '#2e8b6e' },
]
const fondMetier = (hex: string) => (hex === '#ffffff' ? '#dcd9fa' : meler(hex, '#ffffff', 0.76))
const PROMESSES = [
  { titre: 'Cousu et brodé à Bamako', texte: 'À votre nom et à votre fonction.' },
  { titre: 'Espèces ou mobile money', texte: 'Orange Money ou Moov Money.' },
  { titre: 'Devis pour les structures', texte: 'Toute l\'équipe dans la même tenue, avec votre logo.' },
]
const ETAPES = [
  { titre: 'Préparer', texte: 'Les messages, le calendrier et les visuels, au même endroit.' },
  { titre: 'Mobiliser', texte: 'Chaque bénévole reçoit ses missions sur son téléphone.' },
  { titre: 'Mesurer', texte: 'Un bilan de ce qui a été fait, à remettre à vos partenaires.' },
]
const annee = new Date().getFullYear()
</script>

<template>
  <div>
    <CharteBandeauEssai />
    <EnTete />
    <main>
      <section class="ouverture sur-fonce">
        <FilALinge />
        <div class="conteneur deux promesse">
          <h1>Des tenues pour ceux qui soignent, des campagnes pour ceux qui informent</h1>
          <div>
            <p>Yasal Santé réunit à Bamako une boutique, un outil de campagne et des services pour les métiers de la santé.</p>
            <div class="boutons">
              <a :href="boutique('/tenues-medicales')" class="bouton bouton-orange">Trouver ma tenue</a>
              <a :href="campagnes()" class="bouton bouton-blanc">Lancer une campagne</a>
            </div>
          </div>
        </div>
      </section>

      <section id="bibou" class="bande" aria-labelledby="titre-bibou">
        <div class="conteneur">
          <div class="deux bibou-haut">
            <div>
              <img src="/marque/bibou.png" alt="Bibou" width="190" height="73" class="logo-bibou">
              <h2 id="titre-bibou">Votre tenue médicale, brodée à votre nom</h2>
            </div>
            <div>
              <p>Choisissez votre métier : Bibou vous montre les tenues faites pour vous.</p>
              <a :href="boutique()" class="bouton bouton-bleu">Entrer dans la boutique</a>
            </div>
          </div>
          <ul class="metiers">
            <li v-for="m in METIERS" :key="m.slug">
              <a :href="boutique(`/metiers/${m.slug}`)">
                <span class="tuile" :style="{ background: fondMetier(m.hex) }">
                  <svg viewBox="8 8 84 112" aria-hidden="true"><TenueDessinee :forme="m.forme" :hex="m.hex" /></svg>
                </span>
                {{ m.nom }}
              </a>
            </li>
          </ul>
          <ul class="promesses">
            <li v-for="p in PROMESSES" :key="p.titre"><strong>{{ p.titre }}</strong>{{ p.texte }}</li>
          </ul>
        </div>
      </section>

      <section id="campagnes" class="bande bande-sable" aria-labelledby="titre-campagnes">
        <div class="conteneur deux">
          <div class="eventail">
            <img src="/campagnes/reponse.webp" alt="" width="480" height="600" loading="lazy">
            <img src="/campagnes/a-retenir.webp" alt="" width="480" height="600" loading="lazy">
            <img src="/campagnes/quiz.webp" alt="Affiches de la campagne Le Relais Rouge, sur le VIH et le sida" width="480" height="600" loading="lazy">
          </div>
          <div>
            <h2 id="titre-campagnes">Votre campagne de sensibilisation, du premier message au bilan</h2>
            <ol>
              <li v-for="e in ETAPES" :key="e.titre"><strong>{{ e.titre }}</strong>{{ e.texte }}</li>
            </ol>
            <div class="boutons">
              <a :href="parlerCampagne" class="bouton bouton-rouge">Parler de ma campagne</a>
              <a :href="campagnes('/inscription')" class="bouton bouton-contour">Devenir bénévole</a>
            </div>
          </div>
        </div>
      </section>

      <VousEtes />
      <AutresEspaces />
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
.ouverture { background: var(--primaire); color: #fff; overflow: hidden; }
.promesse { padding-block: clamp(24px, 3vw, 40px) clamp(40px, 5vw, 64px); align-items: end; }
.promesse p, .bibou-haut p { margin-bottom: 22px; font-size: 1.12rem; }
.bibou-haut { align-items: end; margin-bottom: 36px; }
.bibou-haut p { color: var(--texte-doux); }
.logo-bibou { width: 190px; height: auto; margin-bottom: 22px; }

.metiers, .promesses, ol { list-style: none; margin: 0; padding: 0; }
.metiers { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 18px; }
.metiers a { display: block; color: var(--texte); font-weight: 700; text-align: center; text-decoration: none; }
.metiers a:hover { text-decoration: underline; }
.tuile { display: block; height: clamp(120px, 13vw, 172px); margin-bottom: 10px; padding: 12px 8px; border-radius: 20px; }
.tuile svg { width: 100%; height: 100%; }
.promesses { display: grid; gap: 28px; margin-top: 44px; }
.promesses li { padding-top: 14px; border-top: 2px dashed var(--orange-bibou); color: var(--texte-doux); }
.promesses strong, ol strong { display: block; color: var(--texte); font-size: 1.15rem; }

.eventail { position: relative; width: 100%; max-width: 520px; aspect-ratio: 1.25; margin: 0 auto; }
.eventail img { position: absolute; width: 46%; height: auto; border-radius: 6px; box-shadow: 0 10px 24px rgb(20 16 12 / 0.28); }
.eventail img:nth-child(1) { left: 3%; top: 16%; transform: rotate(-8deg); }
.eventail img:nth-child(2) { left: 51%; top: 16%; transform: rotate(8deg); }
.eventail img:nth-child(3) { left: 27%; top: 6%; }
ol { display: grid; gap: 16px; margin: 26px 0 30px; color: var(--texte-doux); }

.pied { background: var(--banco); color: #d9cfc2; padding: 40px 0 48px; }
.pied .conteneur { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 16px 48px; }
.pied img { width: 138px; height: auto; }
.pied nav { display: flex; flex-wrap: wrap; gap: 0 26px; }
.pied a { display: inline-flex; align-items: center; min-height: 44px; color: var(--or-clair); }

@media (min-width: 821px) {
  .metiers { grid-template-columns: repeat(6, minmax(0, 1fr)); }
  .promesses { grid-template-columns: repeat(3, minmax(0, 1fr)); }
}
</style>
