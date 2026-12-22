<script setup lang="ts">
const { boutique, campagnes, formation, prestations, telegram } = useEspaces()
const MENU = [
  { nom: 'Boutique Bibou', lien: boutique() },
  { nom: 'Campagnes', lien: campagnes() },
  { nom: 'Formation', lien: formation() },
  { nom: 'Linge et studio', lien: prestations() },
]
</script>

<template>
  <section id="compte" class="bande sur-fonce compte" aria-labelledby="titre-compte">
    <div class="conteneur" :class="{ deux: telegram }">
      <div>
        <h2 id="titre-compte">{{ telegram ? 'Un seul compte, un seul bot Telegram' : 'Un seul compte pour tous les espaces' }}</h2>
        <p>
          Votre numéro de téléphone ouvre tous les espaces.
          <template v-if="telegram">Et si vous préférez Telegram, le bot Yasal Santé est là aussi.</template>
        </p>
        <div class="boutons">
          <a v-if="telegram" :href="telegram" class="bouton bouton-blanc">Ouvrir le bot Telegram</a>
          <a :href="boutique('/inscription')" class="bouton" :class="telegram ? 'bouton-contour' : 'bouton-blanc'">Créer mon compte</a>
        </div>
      </div>
      <div v-if="telegram" class="bulle">
        <p class="qui"><img src="/marque/yasal-sante-icone.png" alt="" width="44" height="44"><strong>Yasal Santé</strong></p>
        <p class="message">Bonjour. Que voulez-vous faire ?</p>
        <div class="touches"><a v-for="m in MENU" :key="m.nom" :href="m.lien">{{ m.nom }}</a></div>
      </div>
    </div>
  </section>
</template>

<style scoped>
.compte { background: var(--vert-nuit); color: #fff; }
.compte h2 + p { max-width: 46ch; margin: 18px 0 26px; font-size: 1.12rem; }
.bulle { width: 100%; max-width: 440px; padding: 22px; border-radius: 24px; background: #cfe0d2; color: var(--texte); justify-self: center; }
.qui { display: flex; align-items: center; gap: 12px; margin-bottom: 16px; }
.message { margin-bottom: 10px; padding: 14px 16px; border-radius: 4px 18px 18px; background: #fff; }
.touches { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
.touches a { display: grid; place-items: center; min-height: 46px; padding: 6px; border-radius: 10px; background: #fff; color: #1a5f8a; font-size: 0.95rem; font-weight: 700; text-align: center; text-decoration: none; }
.touches a:hover { background: var(--coton); }
</style>
