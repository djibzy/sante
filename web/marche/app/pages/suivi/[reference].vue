<script setup lang="ts">
import type { Commande, PartCommande } from '~/types/marche'

// Suivi sans compte : la clé reste sur le téléphone qui a commandé et part dans un en-tête,
// jamais dans l'adresse. Avec un compte, la commande s'ouvre partout.
const route = useRoute()
const reference = String(route.params.reference).toUpperCase()
useSeoMeta({ title: `Commande ${reference}`, robots: 'noindex' })
const { suivis, restaurer, reprendre } = usePanier()
const { jeton, attendre, rafraichir } = useSession()
const base = useRuntimeConfig().public.apiMarche
const commande = ref<Commande | null>(null)
const introuvable = ref(false)

async function appeler(chemin: string, method: 'GET' | 'POST' = 'GET', body?: Record<string, unknown>): Promise<Commande> {
  const essai = () => $fetch<Commande>(`/api/v1/commandes/${encodeURIComponent(reference)}${chemin}`, {
    baseURL: base,
    method,
    body,
    headers: {
      'X-Cle-Suivi': suivis.value.find(s => s.reference === reference)?.cle ?? '',
      ...(jeton.value ? { Authorization: `Bearer ${jeton.value}` } : {}),
    },
  })
  try {
    return await essai()
  } catch (e) {
    if ((e as { status?: number }).status !== 401 || !jeton.value) throw e
    await rafraichir()
    return essai()
  }
}
const { erreur, message, envoi, agir } = useActions(async () => {
  try {
    commande.value = await appeler('')
    introuvable.value = false
  } catch (e) {
    if ((e as { status?: number }).status !== 404) throw e
    introuvable.value = true
  }
})
onMounted(async () => {
  restaurer()
  await attendre()
  await agir(async () => {})
  minuterie = setInterval(relire, 60_000)
})
// La page se tient à jour seule, sans rien dire, tant qu'une boutique y travaille encore.
let minuterie: ReturnType<typeof setInterval> | undefined
const finie = computed(() => commande.value?.parts.every(p => p.statut === 'remise' || p.statut === 'annulee') ?? true)
async function relire() {
  if (document.hidden || finie.value || envoi.value) return
  try {
    const recue = await appeler('')
    if (!envoi.value) commande.value = recue
  } catch {
    // Réseau absent : le prochain passage réessaie, et le bouton « Actualiser » dit l'erreur.
  }
}
onBeforeUnmount(() => clearInterval(minuterie))
const noter = (part: PartCommande, note: number) => agir(async () => {
  await appeler(`/parts/${part.id}/note`, 'POST', { note })
  return `Merci ! Votre note aide les autres clients de ${part.boutique.nom}.`
})
async function recommander() {
  reprendre(commande.value!.parts.flatMap(p => p.lignes))
  await navigateTo('/panier')
}
const annuler = (part: PartCommande) => agir(async () => {
  await appeler(`/parts/${part.id}/annulation`, 'POST')
  return `Commande annulée chez ${part.boutique.nom}.`
})
</script>

<template>
  <div class="etroit">
    <NuxtLink to="/commandes" class="retour"><Picto nom="retour" /> Mes commandes</NuxtLink>
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>
    <template v-if="commande">
      <div v-if="route.query.nouvelle" class="alerte alerte-succes" role="status">
        <strong>Merci ! Votre commande est envoyée.</strong><br>Chaque boutique prépare la sienne et vous appelle si besoin.
      </div>
      <h1>Commande {{ commande.reference }}</h1>
      <p>
        {{ formaterDateHeure(commande.cree_le) }}. Total : <strong>{{ prixF(commande.total) }}</strong>, à payer à la réception en
        {{ PAIEMENTS[commande.paiement] }}.<template v-if="commande.adresse"><br>Livraison : {{ commande.adresse }}</template>
      </p>
      <PartiesCommande :commande="commande" :envoi="envoi" @annuler="annuler" @noter="noter" />
      <p class="boutons suite">
        <button type="button" class="bouton bouton-secondaire" :disabled="envoi" @click="agir(async () => {})">Actualiser</button>
        <button v-if="finie" type="button" class="bouton" @click="recommander">Commander de nouveau</button>
        <NuxtLink to="/" class="bouton bouton-discret">Continuer mes achats</NuxtLink>
      </p>
    </template>
    <div v-else-if="introuvable" class="carte vide">
      <h1>Commande {{ reference }}</h1>
      <p>Elle s'ouvre sur le téléphone qui a commandé, ou avec le compte qui a commandé.</p>
      <NuxtLink :to="{ path: '/connexion', query: { retour: route.path } }" class="bouton">Me connecter</NuxtLink>
    </div>
    <button v-else-if="erreur" type="button" class="bouton" :disabled="envoi" @click="agir(async () => {})">Réessayer</button>
    <p v-else class="aide" role="status">Chargement…</p>
  </div>
</template>

<style scoped>
.suite { margin-top: 18px; }
</style>
