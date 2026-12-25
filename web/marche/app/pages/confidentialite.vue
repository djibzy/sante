<script setup lang="ts">
useSeoMeta({ title: 'Vos données' })
</script>

<template>
  <div class="etroit">
    <h1>Vos données sur le marché</h1>
    <h2>Ce que nous gardons</h2>
    <ul>
      <li>Pour une commande : votre nom, votre numéro, l'adresse de livraison et les produits.</li>
      <li>Pour une boutique : sa fiche, son numéro et ses produits. L'équipe note aussi ce qu'elle a vérifié : numéro d'immatriculation, date de la visite.</li>
      <li>Votre note d'une boutique : elle compte dans sa moyenne, votre nom n'est jamais montré.</li>
      <li>Un signalement de produit est gardé sans votre nom ni votre numéro.</li>
      <li>Votre panier et vos coordonnées restent sur votre téléphone.</li>
    </ul>
    <p>Votre position sert à calculer les distances sur votre téléphone. Elle n'est ni envoyée, ni gardée.</p>
    <h2>Qui voit quoi</h2>
    <ul>
      <li><strong>La boutique</strong> voit seulement la partie de la commande qui la concerne, avec votre nom et votre numéro, et votre adresse si elle vous livre. Un mois après la fin de la commande, elle ne les voit plus.</li>
      <li><strong>L'équipe Yasal Santé</strong> peut ouvrir une commande pour aider en cas de problème. Chaque ouverture est notée.</li>
      <li><strong>Tout le monde</strong> voit la fiche d'une boutique ouverte. Son numéro est donné aux clients qui ont commandé.</li>
    </ul>
    <h2>Combien de temps</h2>
    <p>Trois ans après la fin d'une commande, votre nom, votre numéro et votre adresse en sont effacés.</p>
    <h2>Vos droits</h2>
    <p>
      Dans <NuxtLink to="/compte">votre compte</NuxtLink>, vous pouvez télécharger vos données ou les effacer vous-même.
      Vous avez commandé sans compte ? Écrivez à l'équipe avec la référence de la commande.
      Des copies de sauvegarde chiffrées peuvent garder vos données quelques semaines de plus.
    </p>
  </div>
</template>

<style scoped>
h2 { margin: 24px 0 8px; }
li { margin-bottom: 8px; }
</style>
