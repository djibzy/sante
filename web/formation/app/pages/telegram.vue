<script setup lang="ts">
// Entrée de la mini-app Telegram (commande /etudiants du bot). Un compte relié au bot s'ouvre
// tout seul ; sinon la personne se connecte ou crée son compte une fois, et ce Telegram y est
// alors relié. Un compte de l'équipe se connecte toujours avec son mot de passe.
useSeoMeta({ title: 'Formation dans Telegram', robots: 'noindex' })
const route = useRoute()
const initData = useInitData()
const { utilisateur, attendre, connexionTelegram, lierTelegram } = useSession()
const { reprendre } = useAccesTelegram()
const etat = ref<'chargement' | 'hors-telegram' | 'choix' | 'connexion-requise' | 'pret'>('chargement')
const erreur = ref('')
const message = ref('')
// Le bouton « Rejoindre les staffs » du bot ajoute « vers=staffs ».
const suite = route.query.vers === 'staffs' ? '/staffs' : '/espace'
const retour = encodeURIComponent(`/telegram?relier=1${suite === '/staffs' ? '&vers=staffs' : ''}`)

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
      message.value = 'Ce Telegram est relié à votre compte : vous serez reconnu la prochaine fois, et prévenu des nouveaux quiz.'
    }
    etat.value = 'pret'
  } catch (e) {
    const code = codeErreur(e)
    // Revenu de la conversation avec son code : la demande commencée ici continue.
    if (code === 'non_relie' && await reprendre(donnees)) {
      await navigateTo(`/inscription?retour=${retour}`, { replace: true })
      return
    }
    if (code !== 'non_relie' && code !== 'connexion_requise') erreur.value = messageErreur(e)
    etat.value = utilisateur.value ? 'pret' : code === 'connexion_requise' ? 'connexion-requise' : 'choix'
  }
  if (etat.value === 'pret' && !message.value && !erreur.value) await navigateTo(suite, { replace: true })
})
</script>

<template>
  <section class="conteneur page-compte">
    <div class="carte">
      <h1>Espace étudiants</h1>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>

      <p v-if="etat === 'chargement'" class="aide" role="status">Ouverture de votre espace…</p>
      <template v-else-if="etat === 'hors-telegram'">
        <p>Cette page s'ouvre depuis le bot Telegram de Yasal Santé, avec la commande /etudiants.</p>
        <NuxtLink to="/espace" class="bouton bouton-large">Aller à mon espace</NuxtLink>
      </template>
      <template v-else-if="etat === 'choix'">
        <p>Bienvenue ! La première fois, créez votre compte ou connectez-vous. Ensuite, Telegram vous reconnaîtra.</p>
        <NuxtLink :to="`/inscription?retour=${retour}`" class="bouton bouton-large">Créer mon compte</NuxtLink>
        <p class="bas"><NuxtLink :to="`/connexion?retour=${retour}`">J'ai déjà un compte</NuxtLink></p>
      </template>
      <template v-else-if="etat === 'connexion-requise'">
        <p>Votre compte se connecte avec son mot de passe.</p>
        <NuxtLink :to="`/connexion?retour=${encodeURIComponent(suite)}`" class="bouton bouton-large">Me connecter</NuxtLink>
      </template>
      <NuxtLink v-else :to="suite" class="bouton bouton-large">{{ suite === '/staffs' ? 'Aller aux staffs' : 'Aller à mon espace' }}</NuxtLink>
    </div>
  </section>
</template>
