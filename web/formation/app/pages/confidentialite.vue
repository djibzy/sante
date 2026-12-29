<script setup lang="ts">
useSeoMeta({ title: 'Vos données', robots: 'noindex' })
// Le responsable, le contact et la durée viennent des réglages de l'équipe : ce qui manque est dit.
const { reglages } = useReglagesPublics()
</script>

<template>
  <section class="conteneur etroit">
    <h1>Vos données dans Formation</h1>
    <h2>Ce que nous gardons</h2>
    <ul>
      <li>Votre nom, votre promotion, votre pseudonyme et votre matricule. Pour les staffs, aussi votre école et votre filière.</li>
      <li>Vos staffs : les sujets que vous proposez, ceux que vous avez suivis et vos réponses à leurs exercices.</li>
      <li>Vos réponses aux exercices et aux quiz, vos notes et le temps mis pour répondre.</li>
      <li>Votre avancée dans la révision : les questions vues et la date où elles reviennent.</li>
      <li>Si vous achetez un pack : la date, le montant, le moyen et la référence du paiement, la référence que vous déclarez avec « J'ai payé », et la date où vous acceptez les conditions de vente. Aucun code secret, aucun compte bancaire.</li>
      <li>Si vous invitez un ami, ou venez avec son code : le lien entre vos deux inscriptions, pour compter les jours offerts.</li>
      <li>Les semaines où vous avez travaillé, sans le détail des jours, et la date de votre dernier exercice : elles servent à savoir si l'outil est utile et à vous relancer.</li>
      <li>Les questions que vous proposez, avec la réponse de l'équipe.</li>
      <li>Vos exposés : leur sujet, leur date, votre note et l'appréciation.</li>
      <li>La date à laquelle vous avez accepté cette notice.</li>
    </ul>
    <p>Aucune information sur votre santé ne vous est demandée.</p>
    <h2>Qui voit quoi</h2>
    <ul>
      <li><strong>Votre promotion</strong> voit votre pseudonyme, vos points et votre temps dans le classement, et les exposés que vous présentez. Ni votre nom, ni vos notes d'exposé.</li>
      <li><strong>Si vous présentez un staff</strong>, votre nom, votre école et votre filière sont annoncés dans le groupe Telegram et à l'entrée de la communauté.</li>
      <li><strong>L'équipe de Yasal Santé</strong> voit votre nom, votre pseudonyme et votre progression, pour vérifier votre inscription et vous suivre.</li>
      <li><strong>La personne désignée par votre école</strong>, si votre école est abonnée, voit votre nom, votre matricule, votre pseudonyme et votre progression dans sa classe : exercices, quiz, examens blancs, exposés, moyennes. Ni vos paiements, ni vos packs achetés seul.</li>
      <li><strong>Le professionnel qui relit les questions</strong> ne voit pas la liste des étudiants.</li>
    </ul>
    <p>Dans le groupe Telegram de votre promotion, les autres membres voient ce que votre profil Telegram montre. Vous pouvez y cacher votre numéro, dans les réglages de Telegram.</p>
    <p><strong>Dans le groupe Telegram des staffs</strong>, le bot ne garde rien de ce qui s'écrit ou s'enregistre. Il note seulement les boutons que vous touchez : « Je suis là » et vos réponses à l'exercice. Les meilleurs résultats y paraissent avec le pseudonyme.</p>
    <p>Si vous créez votre compte avec Telegram, ou si vous partagez votre numéro avec le bot, nous gardons le numéro de ce Telegram pour vous reconnaître et vous laisser vous connecter avec. Il s'efface quand vous déliez Telegram, sauf si c'est aussi le numéro de votre compte.</p>
    <p>Si votre compte est relié au bot Telegram, il vous prévient : inscription acceptée, série publiée, quiz bientôt fermé, correction disponible, exposé du lendemain, paiement reçu, fin prochaine de votre pack, question retirée. Après sept jours sans exercice, il vous écrit une fois ; vous pouvez l'arrêter dans <NuxtLink to="/compte">votre compte</NuxtLink>.</p>
    <p><strong>Sur votre téléphone</strong>, les exercices que vous gardez hors ligne et vos réponses en attente d'envoi restent dans le navigateur. Se déconnecter les efface.</p>
    <h2>Combien de temps</h2>
    <p class="texte">{{ reglages?.conservation || 'La durée n\'est pas encore fixée. Vous pouvez effacer vos données vous-même à tout moment.' }}</p>
    <h2>Qui en est responsable</h2>
    <p class="texte">{{ reglages?.responsable || 'Yasal Santé. Ses coordonnées complètes seront écrites ici.' }}</p>
    <p v-if="reglages?.contact" class="texte">Pour nous écrire : {{ reglages.contact }}</p>
    <h2>Vos droits</h2>
    <p>
      Dans <NuxtLink to="/compte">votre compte</NuxtLink>, vous pouvez télécharger vos données de Formation ou les effacer vous-même, à tout moment.
      Un paiement déjà noté reste dans nos comptes, sans lien avec votre nom ; seule sa référence est gardée.
      Des copies de sauvegarde chiffrées peuvent les garder encore quelques semaines.
    </p>
  </section>
</template>

<style scoped>
.texte { white-space: pre-line; overflow-wrap: anywhere; }
</style>
