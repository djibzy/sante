<script setup lang="ts">
const { formation, prestations } = useEspaces()
// « lien » vide : l'espace n'est pas encore ouvert au public (Marché attend ses vendeurs,
// Professionnels l'avis du juriste). Lui donner son adresse suffit pour l'ouvrir ici.
const ESPACES = [
  { nom: 'Formation', texte: 'Des exercices corrigés et des quiz pour les étudiants des écoles de santé.', lien: formation(), trace: 'M3 9l9-4 9 4-9 4ZM7 11v5q5 3 10 0v-5M21 9v6' },
  { nom: 'Linge et studio', texte: 'L\'entretien du linge et la communication des cliniques, CSCom et cabinets.', lien: prestations(), trace: 'M5 3h14v18H5ZM5 8h14M12 18a4 4 0 1 0 0-8a4 4 0 0 0 0 8ZM8 5.5h.1' },
  { nom: 'Le marché', texte: 'Les boutiques santé du quartier, réunies au même endroit.', lien: '', trace: 'M4 10v10h16V10M3 10l2-6h14l2 6ZM10 20v-6h4v6' },
  { nom: 'Professionnels', texte: 'Des emplois et des échanges entre soignants au diplôme vérifié.', lien: '', trace: 'M12 11a4 4 0 1 0 0-8a4 4 0 0 0 0 8ZM4 21q1-7 8-7M14 18l2.5 2.5L21 16' },
]
</script>

<template>
  <section id="espaces" class="bande bande-sable" aria-labelledby="titre-espaces">
    <div class="conteneur">
      <h2 id="titre-espaces">Les autres espaces</h2>
      <ul>
        <li v-for="e in ESPACES" :key="e.nom">
          <span class="picto"><svg width="30" height="30" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path :d="e.trace" /></svg></span>
          <h3>{{ e.nom }}</h3>
          <p>{{ e.texte }}</p>
          <a v-if="e.lien" :href="e.lien" :aria-label="`Ouvrir ${e.nom}`">Ouvrir</a>
          <span v-else class="bientot">Bientôt</span>
        </li>
      </ul>
    </div>
  </section>
</template>

<style scoped>
ul { list-style: none; margin: 28px 0 0; padding: 0; }
li { display: grid; grid-template-columns: 56px minmax(0, 1fr); gap: 4px 16px; align-items: center; padding: 20px 0; border-top: 1px solid var(--bordure); }
li > :nth-child(n + 3) { grid-column: 2; }
.picto { display: grid; place-items: center; width: 56px; height: 56px; border-radius: 16px; background: #e4f2ea; color: var(--primaire); }
h3 { margin: 0; font-size: 1.5rem; }
p { color: var(--texte-doux); }
a, .bientot { display: inline-flex; align-items: center; min-height: 44px; font-weight: 700; }
a { justify-self: start; padding-right: 12px; color: var(--vert-nuit); }
.bientot { color: var(--texte-doux); }
@media (min-width: 821px) {
  li { grid-template-columns: 72px minmax(0, 1fr) minmax(0, 1.7fr) 90px; gap: 24px; }
  li > :nth-child(n + 3) { grid-column: auto; }
}
</style>
