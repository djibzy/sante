<script setup lang="ts">
useSeoMeta({ title: 'Vos données', robots: 'noindex' })
</script>

<template>
  <section class="conteneur etroit">
    <h1>Vos données dans Formation</h1>
    <h2>Ce que nous gardons</h2>
    <ul>
      <li>Votre nom, votre promotion, votre pseudonyme et votre matricule.</li>
      <li>Vos réponses aux exercices et aux quiz, vos notes et le temps mis pour répondre.</li>
      <li>La date à laquelle vous avez accepté cette notice.</li>
    </ul>
    <p>Aucune information sur votre santé ne vous est demandée.</p>
    <h2>Qui voit quoi</h2>
    <ul>
      <li><strong>Votre promotion</strong> voit votre pseudonyme, vos points et votre temps dans le classement. Pas votre nom.</li>
      <li><strong>L'équipe de Yasal Santé</strong> voit votre nom et votre pseudonyme, pour vérifier votre inscription.</li>
      <li><strong>Le professionnel qui relit les questions</strong> ne voit pas la liste des étudiants.</li>
    </ul>
    <p>Dans le groupe Telegram de votre promotion, les autres membres voient ce que votre profil Telegram montre. Vous pouvez y cacher votre numéro, dans les réglages de Telegram.</p>
    <h2>Vos droits</h2>
    <p>
      Dans <NuxtLink to="/compte">votre compte</NuxtLink>, vous pouvez télécharger vos données de Formation ou les effacer vous-même, à tout moment.
      Des copies de sauvegarde chiffrées peuvent les garder encore quelques semaines.
    </p>
  </section>
</template>
