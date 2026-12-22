<script setup lang="ts">
// « Vous êtes… » : chacun trouve ce qui le concerne, quel que soit l'espace qui le propose.
const { boutique, campagnes, formation, prestations } = useEspaces()
const benevole = { titre: 'Agir comme bénévole', texte: 'Des missions sur le terrain ou en ligne.', ou: 'Campagnes', lien: campagnes('/inscription') }
const PROFILS = [
  { nom: 'Soignant', liens: [
    { titre: 'Ma tenue, à mon nom', texte: 'Par métier, par couleur ou par taille.', ou: 'Boutique Bibou', lien: boutique('/tenues-medicales') },
    { titre: 'Suivre ma commande', texte: 'De la coupe à la livraison.', ou: 'Boutique Bibou', lien: boutique('/mes-commandes') },
    benevole,
  ] },
  { nom: 'Étudiant en santé', liens: [
    { titre: 'Réviser avec ma promotion', texte: 'Exercices corrigés, quiz et examens blancs.', ou: 'Formation', lien: formation() },
    { titre: 'Ma première blouse', texte: 'Brodée à mon nom, pour les stages.', ou: 'Boutique Bibou', lien: boutique('/metiers/etudiant') },
    benevole,
  ] },
  { nom: 'Clinique, CSCom', liens: [
    { titre: 'Habiller toute l\'équipe', texte: 'Un devis, votre logo, un nom sur chaque tenue.', ou: 'Boutique Bibou', lien: boutique('/commande-equipe') },
    { titre: 'Confier le linge', texte: 'Collecté, lavé, rendu compté pièce par pièce.', ou: 'Linge et studio', lien: prestations('/entretien-du-linge') },
    { titre: 'Soigner notre image', texte: 'Pages, affiches et vidéos de prévention.', ou: 'Linge et studio', lien: prestations('/studio') },
  ] },
  { nom: 'ONG, association', liens: [
    { titre: 'Lancer une campagne', texte: 'Messages, calendrier, visuels et bénévoles.', ou: 'Campagnes', lien: campagnes() },
    { titre: 'T-shirts et affiches', texte: 'Les supports imprimés de la campagne.', ou: 'Boutique Bibou', lien: boutique('/rayons/campagnes') },
    { titre: 'Devenir partenaire', texte: 'Soutenir une campagne et lire ses résultats.', ou: 'Campagnes', lien: campagnes('/inscription') },
  ] },
]
const choix = ref(0)
const liens = computed(() => PROFILS[choix.value]?.liens ?? [])
</script>

<template>
  <section class="bande" aria-labelledby="titre-profil">
    <div class="conteneur">
      <h2 id="titre-profil">Vous êtes…</h2>
      <div class="choix" role="group" aria-labelledby="titre-profil">
        <button v-for="(p, i) in PROFILS" :key="p.nom" type="button" :aria-pressed="i === choix" @click="choix = i">{{ p.nom }}</button>
      </div>
      <div class="liens" aria-live="polite">
        <a v-for="l in liens" :key="l.titre" :href="l.lien">
          <strong>{{ l.titre }}</strong>
          <span>{{ l.texte }}</span>
          <em>{{ l.ou }}</em>
        </a>
      </div>
    </div>
  </section>
</template>

<style scoped>
.choix { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; margin: 26px 0 22px; }
.choix button {
  min-height: 64px; padding: 10px 14px; border: 2px solid var(--bordure); border-radius: 18px;
  background: #fff; color: var(--texte); font: inherit; font-size: 1.05rem; font-weight: 700; cursor: pointer;
}
.choix button:hover { border-color: var(--primaire); }
.choix button[aria-pressed='true'] { background: var(--primaire); border-color: var(--primaire); color: #fff; }
.liens { display: grid; gap: 14px; }
.liens a { display: flex; flex-direction: column; gap: 8px; min-height: 140px; padding: 24px; border-radius: 20px; background: var(--sable); color: var(--texte); text-decoration: none; }
.liens a:hover strong { text-decoration: underline; }
.liens strong { font-family: var(--police-titres); font-weight: 600; font-size: 1.45rem; line-height: 1.15; }
.liens span { color: var(--texte-doux); }
.liens em { margin-top: auto; font-style: normal; font-weight: 700; color: var(--vert-nuit); }
@media (min-width: 821px) {
  .choix { grid-template-columns: repeat(4, minmax(0, 1fr)); }
  .liens { grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 28px; }
}
</style>
