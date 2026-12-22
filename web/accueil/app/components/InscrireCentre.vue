<script setup lang="ts">
const { inscrireCentre } = useEspaces()
const FICHE = [
  { nom: 'Type et commune', valeur: 'CSCom, clinique, pharmacie…' },
  { nom: 'Téléphone', valeur: 'Pour appeler d\'un geste' },
  { nom: 'Horaires', valeur: 'Jours ouvrés et gardes' },
  { nom: 'Services', valeur: 'Maternité, vaccination…' },
  { nom: 'Vérification', valeur: 'La date du dernier contrôle' },
]
</script>

<template>
  <section id="annuaire" class="bande bande-sable" aria-labelledby="titre-annuaire">
    <div class="conteneur deux">
      <div>
        <h2 id="titre-annuaire">Votre centre de santé dans l'annuaire</h2>
        <p>L'annuaire ouvre bientôt. CSCom, CSRéf, clinique, cabinet ou pharmacie : inscrivez-vous dès maintenant. L'inscription est gratuite, et aucune place ne s'achète.</p>
        <a :href="inscrireCentre" class="bouton">Inscrire mon centre</a>
      </div>
      <div class="fiche">
        <h3>Ce que montrera votre fiche</h3>
        <dl><div v-for="f in FICHE" :key="f.nom"><dt>{{ f.nom }}</dt><dd>{{ f.valeur }}</dd></div></dl>
      </div>
    </div>
  </section>
</template>

<style scoped>
p { max-width: 48ch; margin: 18px 0 26px; color: var(--texte-doux); font-size: 1.12rem; }
.fiche { width: 100%; max-width: 480px; justify-self: center; padding: 28px clamp(20px, 2.5vw, 32px); background: #fff; box-shadow: 8px 9px 0 var(--bordure); }
h3 { margin: 0 0 16px; font-size: 1.55rem; line-height: 1.15; }
dl { margin: 0; }
dl div { display: flex; justify-content: space-between; gap: 16px; padding: 11px 0; border-top: 1px solid var(--bordure); }
dt { color: var(--texte-doux); }
dd { margin: 0; font-weight: 700; text-align: right; }
</style>
