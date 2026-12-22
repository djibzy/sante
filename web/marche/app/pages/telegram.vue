<script setup lang="ts">
// Entrée de la mini-app Telegram (commande /marche du bot). Un compte relié au bot s'ouvre tout
// seul ; sinon la personne achète sans compte, ou se connecte une fois, et ce Telegram est alors
// relié à son compte. Un compte de l'équipe se connecte toujours avec son mot de passe.
useSeoMeta({ title: 'La boutique dans Telegram', robots: 'noindex' })
const route = useRoute()
const initData = useInitData()
const { utilisateur, attendre, connexionTelegram, lierTelegram } = useSession()
const etat = ref<'chargement' | 'hors-telegram' | 'choix' | 'connexion-requise' | 'pret'>('chargement')
const erreur = ref('')
const message = ref('')
const retour = { retour: '/telegram?relier=1' }
const codeErreur = (e: unknown) => (e as { data?: { detail?: { code?: string } } })?.data?.detail?.code

onMounted(async () => {
  const donnees = initData.value
  if (!donnees) {
    etat.value = 'hors-telegram'
    return
  }
  await attendre()
  try {
    if (!utilisateur.value) await connexionTelegram(donnees)
    else if (route.query.relier) {
      await lierTelegram(donnees)
      message.value = 'Ce Telegram est relié à votre compte : vous serez reconnu la prochaine fois, et prévenu de vos commandes.'
    }
    etat.value = 'pret'
  } catch (e) {
    const code = codeErreur(e)
    if (code !== 'non_relie' && code !== 'connexion_requise') erreur.value = messageErreur(e)
    etat.value = utilisateur.value ? 'pret' : code === 'connexion_requise' ? 'connexion-requise' : 'choix'
  }
  if (etat.value === 'pret' && !message.value && !erreur.value) await navigateTo('/', { replace: true })
})
</script>

<template>
  <section class="page-compte">
    <div class="carte">
      <h1>La boutique dans Telegram</h1>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>

      <p v-if="etat === 'chargement'" class="aide" role="status">Ouverture de la boutique…</p>
      <template v-else-if="etat === 'hors-telegram'">
        <p>Cette page s'ouvre depuis le bot Telegram de Yasal Santé, avec la commande /marche.</p>
        <NuxtLink to="/" class="bouton bouton-large">Aller à la boutique</NuxtLink>
      </template>
      <template v-else-if="etat === 'choix'">
        <p>Bienvenue ! Vous pouvez commander tout de suite, sans compte.</p>
        <NuxtLink to="/" class="bouton bouton-jaune bouton-large">Voir les produits</NuxtLink>
        <p class="bas">Pour vendre, ou être prévenu ici de vos commandes :</p>
        <p class="bas">
          <NuxtLink :to="{ path: '/connexion', query: retour }">J'ai déjà un compte</NuxtLink> ou
          <NuxtLink :to="{ path: '/inscription', query: retour }">créer mon compte</NuxtLink>
        </p>
      </template>
      <template v-else-if="etat === 'connexion-requise'">
        <p>Votre compte se connecte avec son mot de passe.</p>
        <NuxtLink to="/connexion" class="bouton bouton-large">Me connecter</NuxtLink>
        <p class="bas"><NuxtLink to="/">Voir les produits</NuxtLink></p>
      </template>
      <NuxtLink v-else to="/" class="bouton bouton-large">Voir les produits</NuxtLink>
    </div>
  </section>
</template>
