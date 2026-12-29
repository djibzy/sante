<script setup lang="ts">
import type { Notice } from '~/types/professionnels'

useSeoMeta({ title: 'Vos données', robots: 'noindex' })
const { appeler } = useApiProfessionnels()
const notice = ref<Notice | null>(null)
onMounted(async () => {
  notice.value = await appeler<Notice>('/api/v1/notice').catch(() => null)
})
</script>

<template>
  <section class="conteneur etroit">
    <h1>Vos données dans Yasal Santé Pro</h1>
    <p v-if="notice?.responsable">Responsable de ces données : <strong>{{ notice.responsable }}</strong>. Contact : {{ notice.contact }}.</p>
    <p v-else class="alerte alerte-info">Cette notice est un projet : le responsable des données n'est pas encore indiqué, et aucun diplôme n'est demandé.</p>
    <h2>La photo de votre diplôme</h2>
    <ul>
      <li>Elle sert à une seule chose : vérifier que vous êtes professionnel de santé.</li>
      <li>Elle est chiffrée dès sa réception. Seuls les modérateurs désignés peuvent l'ouvrir, et chaque ouverture est notée avec sa date.</li>
      <li>Elle est effacée {{ notice?.photos_jours ?? 30 }} jours après la décision. Nous gardons seulement le résultat.</li>
    </ul>
    <h2>Ce que nous gardons aussi</h2>
    <ul>
      <li>Votre nom, votre métier, votre lieu de travail, votre ville et, si vous le donnez, votre numéro au tableau de l'Ordre.</li>
      <li>Vos messages dans le canal et les annonces que vous proposez.</li>
      <li>Si vous dites chercher un poste : le numéro où vous appeler. Cela s'arrête seul après {{ notice?.disponible_jours ?? 90 }} jours, ou dès que vous le décidez.</li>
      <li>Un nouveau diplôme (autre métier, autre nom) suit les mêmes règles que le premier.</li>
      <li>Une demande refusée et sans suite est effacée au bout de {{ notice?.refus_jours ?? 90 }} jours.</li>
    </ul>
    <h2>Les groupes anonymes</h2>
    <ul>
      <li>Les autres membres et les modérateurs ne voient ni votre nom, ni votre fiche. Vous portez un numéro, qui change à chaque discussion.</li>
      <li>À côté de votre message, nous gardons un code tiré de votre compte, pas votre nom. Il sert à retirer votre message, à l'effacer à votre demande, ou à vous empêcher d'écrire si un modérateur vous exclut.</li>
      <li><strong>Ce n'est pas un secret absolu.</strong> La personne qui administre le serveur pourrait retrouver l'auteur d'un message, par exemple si la justice l'exige. Et votre façon d'écrire, ou un détail de votre service, peut vous faire reconnaître.</li>
      <li>Une discussion est effacée un an après sa dernière réponse. Une exclusion dure jusqu'à sa fin, même si vous effacez vos données.</li>
    </ul>
    <h2>Qui voit quoi</h2>
    <ul>
      <li><strong>Les autres professionnels vérifiés</strong> voient votre nom, votre métier et vos messages dans le canal.</li>
      <li><strong>Les modérateurs</strong> voient votre fiche complète et la photo.</li>
      <li><strong>La gestion</strong> voit votre nom à côté des annonces que vous proposez et dans le journal. Jamais votre diplôme. Si vous dites chercher un poste, elle voit aussi votre métier, votre ville et le numéro donné ; elle demande votre accord avant de parler de vous à un employeur.</li>
      <li><strong>Un employeur</strong> à qui vous donnez votre identifiant et votre nom peut vérifier qu'ils vont ensemble, et lit votre métier. Sans les deux, il n'apprend rien. Il ne voit jamais votre diplôme.</li>
      <li><strong>Bibou</strong> ne sait rien de vous, sauf si vous demandez le prix professionnel : il sait alors que votre compte y a droit. Une suspension, ou l'effacement de vos données ici, le retire.</li>
    </ul>
    <p>Dans le groupe Telegram, les autres membres voient ce que votre profil Telegram montre. Vous pouvez y cacher votre numéro dans les réglages de Telegram.</p>
    <h2>Sans compte professionnel</h2>
    <ul>
      <li><strong>S'inscrire à une formation du catalogue</strong> donne votre nom et votre numéro à son organisateur et à la gestion. Ils sont effacés {{ notice?.inscrits_jours ?? 60 }} jours après la formation. Pour les effacer avant, écrivez au contact indiqué en haut de cette page.</li>
      <li><strong>Déposer une offre d'emploi</strong> garde votre nom à côté de l'offre, pour l'équipe seulement.</li>
    </ul>
    <h2>Vos patients</h2>
    <p>N'écrivez jamais d'information sur un patient, même sans son nom. Un tel message est retiré.</p>
    <h2>Vos droits</h2>
    <p>
      Dans <NuxtLink to="/compte">votre compte</NuxtLink>, vous pouvez télécharger vos données, voir quand votre diplôme a été ouvert, et tout effacer vous-même. La réponse sur votre diplôme vous parvient par Telegram si vous l'avez relié, sinon parfois par SMS.
      Des copies de sauvegarde peuvent garder vos données jusqu'à trois mois ; la photo y reste chiffrée. Après un effacement, le journal garde la trace des décisions prises, sans votre nom.
    </p>
  </section>
</template>
