<script setup lang="ts">
// Petit pied de page, sur tous les écrans. La première ligne change selon la personne et l'écran
// (les espaces voisins dans une campagne, l'aide du bénévole…). Dessous, en tout petit, les autres
// outils de Yasal Santé, puis la signature, toujours tout en bas.
const route = useRoute()
const { moi, pret, coordonne, espaces, ouvre } = useMoi()
const { outils } = useOutils()
const annuaireOuvert = useAnnuaireOuvert()

interface Lien { nom: string; lien: string }
const liens = computed<Lien[]>(() => {
  if (!pret.value) return []
  const [, campagne, espace] = /^\/campagnes\/(CA-\d+)\/(\w+)/i.exec(route.path) ?? []
  let choix: Lien[]
  if (coordonne.value && campagne && espace) {
    choix = espaces.value.map(e => ({ nom: ESPACES[e].nom, lien: adressePage(campagne, e) }))
  }
  else if (coordonne.value) {
    choix = [
      ...(moi.value?.gere_les_acces ? [{ nom: 'Accès', lien: '/acces' }] : []),
      ...(ouvre('cadrage') || ouvre('publications') || ouvre('benevoles') ? [{ nom: 'Journées mondiales', lien: '/journees' }] : []),
      { nom: 'Bibliothèque', lien: '/bibliotheque' },
    ]
  }
  else if (moi.value?.role === 'benevole') {
    choix = [
      { nom: 'Textes à partager', lien: '/benevole?voir=textes' },
      { nom: 'Signaler un problème', lien: '/benevole?voir=signalement' },
    ]
  }
  else if (moi.value?.role === 'partenaire') {
    choix = [{ nom: 'Espace partenaire', lien: '/partenaire' }, { nom: 'Bibliothèque', lien: '/bibliotheque' }]
  }
  else {
    choix = [{ nom: 'Campagnes', lien: '/decouvrir' }, { nom: 'Missions', lien: '/missions' }, { nom: 'Vérifier une attestation', lien: '/verifier' }]
  }
  // L'écran déjà ouvert n'a pas besoin de son propre lien.
  return choix.filter(l => l.lien !== route.path && l.lien !== route.fullPath)
})
const autresOutils = computed(() => outils.filter(o => o.cle !== 'campagnes' && (o.cle !== 'annuaire' || annuaireOuvert.value)))
</script>

<template>
  <footer class="pied">
    <div class="bogolan" aria-hidden="true" />
    <div class="conteneur contenu">
      <div v-if="liens.length || route.path !== '/confidentialite'" class="raccourcis">
        <nav v-if="liens.length" aria-label="Raccourcis">
          <NuxtLink v-for="l in liens" :key="l.lien" :to="l.lien">{{ l.nom }}</NuxtLink>
        </nav>
        <NuxtLink v-if="route.path !== '/confidentialite'" to="/confidentialite">Vos données</NuxtLink>
      </div>
      <nav v-if="autresOutils.length" class="outils" aria-label="Les autres outils de Yasal Santé">
        <span>Nos autres outils</span>
        <a v-for="o in autresOutils" :key="o.cle" :href="o.url" :title="o.pour">{{ o.nom }}</a>
      </nav>
      <CharteSignature nom="Campagnes" class="signature" />
    </div>
  </footer>
</template>

<style scoped>
/* Banco, chevrons du bogolan, liens en or clair (8,6:1) : docs/marque.md. */
.pied { margin-top: 28px; background: var(--banco); color: #cfc5b6; font-size: 0.88rem; }
.bogolan { height: 14px; background: var(--motif-bogolan) repeat-x center; }
.contenu { position: relative; display: flex; flex-direction: column; align-items: center; padding-bottom: 4px; }
.raccourcis { display: flex; flex-wrap: wrap; align-items: center; justify-content: center; column-gap: 18px; }
.raccourcis a, .outils a { display: inline-flex; align-items: center; min-height: 44px; color: inherit; text-decoration: none; }
.raccourcis a:hover { text-decoration: underline; text-underline-offset: 4px; }
/* Les raccourcis et « Vos données » passent à la ligne ensemble. */
.raccourcis nav { display: contents; }
.raccourcis { column-gap: 14px; font-size: 0.85rem; }
.raccourcis a { position: relative; color: var(--or-clair); font-weight: 650; }
/* Plus serrée que sur les autres sites : ce pied de page reste petit. */
.contenu .signature { margin-top: 0; padding-top: 0; font-size: 0.82rem; }
/* Un point d'or entre deux raccourcis, comme sur le bogolan. Pas sur un téléphone ni en grand
   texte : les liens y passent à la ligne, et un point resterait seul au début. */
@media (min-width: 45em) {
  .raccourcis a + a::before, .raccourcis nav + a::before { content: ''; position: absolute; left: -9px; width: 4px; height: 4px; border-radius: 50%; background: var(--or-du-mali); }
}
/* Une invitation discrète : petits caractères, sous un filet. Les lignes gardent 28 px au doigt. */
.outils { display: flex; flex-wrap: wrap; align-items: center; justify-content: center; column-gap: 14px; width: 100%; padding: 5px 0 6px; border-top: 1px solid #3a342e; font-size: 0.78rem; }
.outils span { opacity: 0.8; }
.outils a { min-height: 28px; text-decoration: underline; text-underline-offset: 3px; }
/* Sur un téléphone, tout tient en moins de 200 px (essais/parcours.py). */
@media (max-width: 719.98px) { .raccourcis a { min-height: 32px; } .contenu .signature :deep(a) { min-height: 36px; } }
@media (max-width: 359.98px) { .contenu .outils { padding: 2px 0; } .contenu .signature :deep(a) { min-height: 34px; } }
@media (min-width: 720px) {
  .contenu { flex-flow: row wrap; justify-content: space-between; gap: 0 24px; }
  .outils { width: auto; margin-left: auto; column-gap: 20px; border-top: 0; }
}
</style>
