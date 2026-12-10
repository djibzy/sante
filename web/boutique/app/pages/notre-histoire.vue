<script setup lang="ts">
// Notre histoire : qui est Bibou, ce que fait l'atelier de Bamako, ce que la boutique ne fait
// pas (médicaments, données de santé) et la maison Yasal Santé. Texte propre à Bibou, à relire
// par le propriétaire ; aucun chiffre ni date qui ne soit vérifié.
useSeoMeta({
  title: 'Notre histoire',
  description: 'Bibou, par Yasal Santé : tenues médicales brodées à Bamako, kits et papeterie pour les soignants et les structures de santé du Mali.',
})
const ENGAGEMENTS = [
  { titre: 'Brodé à Bamako', texte: 'Les noms, fonctions et logos sont brodés dans notre atelier, à Bamako. Vous suivez chaque étape de la fabrication sur votre lien de suivi.' },
  { titre: 'Un prix juste pour les soignants', texte: 'Un prix professionnel pour les soignants et les structures, et des prix dégressifs quand toute une équipe s\'équipe.' },
  { titre: 'Payer comme vous payez déjà', texte: 'En espèces, par Orange Money ou par Moov Money, à la livraison, au retrait ou en ligne une fois la commande confirmée.' },
  { titre: 'Des personnes, pas un robot', texte: 'Une question ? Une personne de l\'équipe vous répond sur WhatsApp ou vous rappelle.' },
]
</script>

<template>
  <section class="conteneur histoire">
    <EnteteListe titre="Notre histoire" description="Bibou habille et équipe celles et ceux qui soignent, au Mali." />

    <div class="texte">
      <h2>Pourquoi Bibou</h2>
      <p>
        Une blouse bien coupée, à son nom, qui tient au lavage : c'est le premier outil d'une
        infirmière, d'une sage-femme ou d'un médecin, et c'est souvent le plus difficile à trouver.
        Bibou est né pour ça : des tenues médicales et du matériel de qualité, au bon prix, sans
        avoir à les faire venir de loin.
      </p>
      <h2>Fait ici, avec soin</h2>
      <p>
        Notre atelier brode les noms, les fonctions et les logos des structures. La papeterie
        professionnelle (ordonnanciers, registres, carnets numérotés) est imprimée à votre en-tête
        par notre imprimeur partenaire, après votre accord sur une épreuve. Les kits sont composés
        article par article et assemblés à l'atelier.
      </p>
      <h2>Ce que nous ne faisons pas</h2>
      <p>
        Bibou ne vend pas de médicaments en ligne. Les articles du domaine pharmaceutique ne sont
        ni vendus ni affichés avec un prix sur le site : notre pharmacien partenaire les délivre,
        comme la loi le prévoit. Et nous ne vous demandons jamais d'information sur votre santé.
      </p>
      <h2>Une maison : Yasal Santé</h2>
      <p>
        Bibou est la boutique de Yasal Santé. La même maison propose l'entretien du linge des
        structures de santé et accompagne les campagnes de sensibilisation ; la formation continue
        des soignants et un studio de communication santé suivront.
      </p>
    </div>

    <div class="engagements">
      <div v-for="e in ENGAGEMENTS" :key="e.titre" class="carte engagement">
        <h3>{{ e.titre }}</h3>
        <p>{{ e.texte }}</p>
      </div>
    </div>

    <div class="carte suite">
      <NuxtLink to="/tenues-medicales" class="bouton">Voir les tenues</NuxtLink>
      <NuxtLink to="/services" class="bouton bouton-secondaire">Nos autres services</NuxtLink>
      <NuxtLink to="/contact" class="bouton bouton-secondaire">Nous contacter</NuxtLink>
    </div>
  </section>
</template>

<style scoped>
.histoire { display: grid; gap: 24px; }
.texte { max-width: 70ch; }
.texte h2 { font-size: 1.25rem; margin: 24px 0 6px; }
.texte h2:first-child { margin-top: 0; }
.texte p { margin: 0; }
.engagements { display: grid; gap: 14px; grid-template-columns: repeat(auto-fit, minmax(min(100%, 230px), 1fr)); }
.engagement { padding: 18px; }
.engagement h3 { margin: 0 0 6px; font-size: 1.05rem; }
.engagement p { margin: 0; color: var(--texte-doux); }
.suite { padding: 18px; display: flex; flex-wrap: wrap; gap: 10px; }
</style>
