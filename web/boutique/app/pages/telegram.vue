<script setup lang="ts">
// Entrée de la mini-app Telegram (bouton « Boutique » du bot). Un compte relié au bot s'ouvre
// tout seul ; sinon la personne achète sans compte, ou se connecte, et ce Telegram est alors
// relié à son compte. Ensuite : la boutique, pour la vente seulement.
useSeoMeta({ title: 'Bibou dans Telegram', robots: 'noindex' })
const route = useRoute()
const { initData } = useMiniApp()
const { utilisateur, attendre, connexionTelegram, lierTelegram } = useSession()
const { reprendre } = useAccesTelegram()
const etat = ref<'chargement' | 'hors-telegram' | 'choix' | 'connexion-requise' | 'pret'>('chargement')
const erreur = ref('')
const message = ref('')
const retourConnexion = `/connexion?retour=${encodeURIComponent('/telegram?relier=1')}`

const retourInscription = `/inscription?retour=${encodeURIComponent('/telegram?relier=1')}`

const codeErreur = (e: unknown) => (e as { data?: { detail?: { code?: string } } })?.data?.detail?.code

onMounted(async () => {
  initData.value ||= lireInitData()
  if (!initData.value) {
    etat.value = 'hors-telegram'
    return
  }
  await attendre()
  if (utilisateur.value) {
    if (route.query.relier) {
      try {
        await lierTelegram(initData.value)
        message.value = 'Ce Telegram est maintenant relié à votre compte : la prochaine fois, la boutique vous reconnaîtra.'
      } catch (e) {
        erreur.value = messageErreur(e)
      }
    }
    etat.value = 'pret'
    return
  }
  try {
    await connexionTelegram(initData.value)
    etat.value = 'pret'
  } catch (e) {
    const code = codeErreur(e)
    // Revenu de la conversation avec son code : la demande commencée ici continue.
    if (code === 'non_relie' && await reprendre(initData.value)) {
      await navigateTo(retourInscription, { replace: true })
      return
    }
    if (code === 'non_relie') etat.value = 'choix'
    else if (code === 'connexion_requise') etat.value = 'connexion-requise'
    else {
      erreur.value = messageErreur(e)
      etat.value = 'choix'
    }
  }
  if (etat.value === 'pret' && !message.value) await navigateTo('/', { replace: true })
})
</script>

<template>
  <section class="conteneur formulaire">
    <div class="carte">
      <h1>Bibou dans Telegram</h1>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>

      <p v-if="etat === 'chargement'" class="aide">Ouverture de la boutique…</p>

      <template v-else-if="etat === 'hors-telegram'">
        <p>Cette page s'ouvre depuis le bot Telegram de Yasal Santé, bouton « Boutique ».</p>
        <NuxtLink to="/" class="bouton bouton-large">Aller à la boutique</NuxtLink>
      </template>

      <template v-else-if="etat === 'choix'">
        <p>Bienvenue ! Vous pouvez commander tout de suite, sans compte : un lien de suivi vous est donné.</p>
        <NuxtLink to="/" class="bouton bouton-large">Voir les produits</NuxtLink>
        <p class="aide">
          Vous avez déjà un compte Yasal Santé ? Connectez-vous une fois : ce Telegram sera relié à votre compte
          et la boutique vous reconnaîtra ensuite.
        </p>
        <NuxtLink :to="retourConnexion" class="bouton bouton-secondaire">Me connecter</NuxtLink>
        <p class="aide">Pas encore de compte ? <NuxtLink :to="retourInscription">Créer un compte</NuxtLink></p>
      </template>

      <template v-else-if="etat === 'connexion-requise'">
        <p>Votre compte se connecte avec son mot de passe.</p>
        <NuxtLink :to="retourConnexion" class="bouton bouton-large">Me connecter</NuxtLink>
        <NuxtLink to="/" class="bouton bouton-discret">Voir les produits</NuxtLink>
      </template>

      <template v-else-if="etat === 'pret'">
        <NuxtLink to="/" class="bouton bouton-large">Voir les produits</NuxtLink>
      </template>
    </div>
  </section>
</template>

<style scoped>
.formulaire { max-width: 460px; padding-top: 32px; }
.carte { display: grid; gap: 12px; padding: 24px; }
.carte p { margin: 0; }
</style>
