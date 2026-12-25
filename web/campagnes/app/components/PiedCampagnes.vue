<script setup lang="ts">
// Petit pied de page : deux lignes, sur tous les écrans. La première change selon la personne et
// l'écran (les espaces voisins dans une campagne, l'aide du bénévole…) ; la seconde ne change pas.
// Les autres outils de Yasal Santé s'ouvrent d'un geste, pour ne pas allonger la page.
const route = useRoute()
const { moi, pret, coordonne, espaces, ouvre } = useMoi()
const { outils } = useOutils()
const annuaireOuvert = useAnnuaireOuvert()
const annee = new Date().getFullYear()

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

const menuOutils = ref<HTMLDetailsElement | null>(null)
watch(() => route.fullPath, () => {
  if (menuOutils.value) menuOutils.value.open = false
})
</script>

<template>
  <footer class="pied">
    <div class="bogolan" aria-hidden="true" />
    <div class="conteneur contenu">
      <nav v-if="liens.length" class="raccourcis" aria-label="Raccourcis">
        <NuxtLink v-for="l in liens" :key="l.lien" :to="l.lien">{{ l.nom }}</NuxtLink>
      </nav>
      <div class="signature">
        <img src="/marque/yasal-sante-blanc.png" alt="Yasal Santé" width="68" height="20" class="logo">
        <span class="annee">© {{ annee }}</span>
        <NuxtLink v-if="route.path !== '/confidentialite'" to="/confidentialite">Vos données</NuxtLink>
        <details v-if="autresOutils.length" ref="menuOutils" class="outils">
          <summary>Nos outils</summary>
          <ul>
            <li v-for="o in autresOutils" :key="o.cle"><a :href="o.url">{{ o.nom }}</a></li>
          </ul>
        </details>
      </div>
    </div>
  </footer>
</template>

<style scoped>
/* Banco, chevrons du bogolan, liens en or clair (8,6:1) : docs/marque.md. */
.pied { margin-top: 28px; background: var(--banco); color: #cfc5b6; font-size: 0.88rem; }
.bogolan { height: 14px; background: var(--motif-bogolan) repeat-x center; }
.contenu { position: relative; display: flex; flex-direction: column; align-items: center; padding-bottom: 4px; }
.raccourcis, .signature { display: flex; flex-wrap: wrap; align-items: center; justify-content: center; column-gap: 18px; }
.pied a, .outils summary { display: inline-flex; align-items: center; min-height: 44px; }
.pied a { color: inherit; text-decoration: none; }
.pied a:hover { text-decoration: underline; text-underline-offset: 4px; }
.raccourcis { column-gap: 14px; font-size: 0.85rem; }
.raccourcis a { position: relative; color: var(--or-clair); font-weight: 650; }
/* Sur un téléphone, la signature tient sur une ligne. */
.signature { column-gap: 12px; font-size: 0.82rem; }
/* Un point d'or entre deux raccourcis, comme sur le bogolan. Pas sur un écran très étroit ou en
   grand texte : les liens y passent à la ligne, et un point resterait seul au début. */
@media (min-width: 22em) {
  .raccourcis a + a::before { content: ''; position: absolute; left: -9px; width: 4px; height: 4px; border-radius: 50%; background: var(--or-du-mali); }
}
@media (max-width: 21.99em) { .annee { display: none; } }
.logo { height: 20px; width: auto; }
.outils summary { cursor: pointer; list-style: none; gap: 6px; }
.outils summary::-webkit-details-marker { display: none; }
.outils summary::after { content: ''; width: 6px; height: 6px; border: solid currentColor; border-width: 2px 2px 0 0; transform: translateY(2px) rotate(-45deg); }
.outils[open] summary::after { transform: translateY(-2px) rotate(135deg); }
/* La liste s'ouvre au-dessus du pied de page : la page ne s'allonge pas. */
.outils ul {
  position: absolute; right: 16px; bottom: calc(100% + 4px); z-index: 20; margin: 0; padding: 6px 16px; list-style: none;
  border: 1px solid #3a342e; border-radius: 14px; background: var(--banco); box-shadow: var(--ombre);
}
.outils li a { width: 100%; color: var(--coton); }
@media (min-width: 720px) {
  .contenu { flex-direction: row; justify-content: space-between; gap: 24px; }
  .signature { margin-left: auto; column-gap: 18px; }
}
</style>
