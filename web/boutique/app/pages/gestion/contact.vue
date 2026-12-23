<script setup lang="ts">
// Messages laissés sur la page « Nous contacter » : l'équipe rappelle ou répond sur WhatsApp,
// puis marque le message traité. Réservé aux postes qui voient les clients et les commandes.
useSeoMeta({ title: 'Messages du site', robots: 'noindex' })
interface Demande {
  id: string
  nom: string
  telephone: string
  objet: string
  libelle_objet: string
  reference: string | null
  message: string
  a_photo: boolean
  cree_le: string
  traitee_le: string | null
}
interface PageDemandes { elements: Demande[], a_traiter: number }

const route = useRoute()
const { appeler } = useApiBoutique()
const { verifie, autorise } = useEquipe()
const toutes = computed(() => route.query.toutes === '1')
const resultat = ref<PageDemandes | null>(null)
const erreur = ref('')
const envoi = ref<string | null>(null)

async function charger() {
  if (!autorise.value) return
  try {
    resultat.value = await appeler<PageDemandes>('/api/v1/admin/contact', { query: { toutes: toutes.value } })
    erreur.value = ''
  } catch (e) {
    erreur.value = messageErreur(e)
  }
}

async function traiter(demande: Demande) {
  envoi.value = demande.id
  try {
    await appeler(`/api/v1/admin/contact/${demande.id}/traitee`, { method: 'POST' })
    await charger()
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    envoi.value = null
  }
}

// La photo d'une tenue demandée est privée : lue avec la session, à la demande, jamais par une
// adresse publique. Chaque ouverture est journalisée.
const photos = reactive<Record<string, string>>({})
async function voirPhoto(demande: Demande) {
  envoi.value = demande.id
  try {
    const image = await appeler<Blob>(`/api/v1/admin/contact/${demande.id}/photo`, { responseType: 'blob' })
    photos[demande.id] = URL.createObjectURL(image)
    erreur.value = ''
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    envoi.value = null
  }
}
onBeforeUnmount(() => Object.values(photos).forEach(URL.revokeObjectURL))

const whatsapp = (d: Demande) => `https://wa.me/${d.telephone.replace('+', '')}?text=${encodeURIComponent(`Bonjour ${d.nom.split(' ')[0]}, c'est Bibou. Nous avons bien reçu votre message.`)}`

watch([verifie, toutes], charger)
</script>

<template>
  <section class="conteneur gestion">
    <AccesEquipe>
      <h1>Messages du site</h1>
      <p class="aide consigne">
        Les messages laissés sur la page « Nous contacter » et les tenues demandées avec une photo. Rappelez ou répondez sur WhatsApp, puis
        marquez le message traité.
      </p>
      <nav class="onglets" aria-label="Filtrer les messages">
        <NuxtLink :to="{ query: {} }" class="onglet" :class="{ actif: !toutes }" :aria-current="!toutes ? 'page' : undefined">
          À traiter<template v-if="resultat"> ({{ resultat.a_traiter }})</template>
        </NuxtLink>
        <NuxtLink :to="{ query: { toutes: '1' } }" class="onglet" :class="{ actif: toutes }" :aria-current="toutes ? 'page' : undefined">Tous</NuxtLink>
      </nav>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <p v-if="resultat && !resultat.elements.length" class="aide">Aucun message à traiter.</p>
      <ul v-if="resultat" class="messages">
        <li v-for="d in resultat.elements" :key="d.id" class="carte un-message">
          <div class="entete-message">
            <strong>{{ d.nom }}</strong>
            <span class="pastille">{{ d.libelle_objet }}</span>
            <NuxtLink v-if="d.reference" :to="`/gestion/commandes/${d.reference}`">{{ d.reference }}</NuxtLink>
            <span class="aide">{{ formaterDateHeure(d.cree_le) }}</span>
          </div>
          <p class="texte">{{ d.message }}</p>
          <img v-if="photos[d.id]" :src="photos[d.id]" :alt="`Tenue demandée par ${d.nom}`" class="photo-demande">
          <button v-else-if="d.a_photo" type="button" class="bouton bouton-secondaire voir-photo" :disabled="envoi === d.id" @click="voirPhoto(d)">Voir la photo</button>
          <div class="actions">
            <a :href="`tel:${d.telephone}`" class="bouton bouton-secondaire">Appeler le {{ formaterTelephone(d.telephone) }}</a>
            <a :href="whatsapp(d)" target="_blank" rel="noopener" class="bouton bouton-secondaire">WhatsApp</a>
            <button v-if="!d.traitee_le" type="button" class="bouton" :disabled="envoi === d.id" @click="traiter(d)">Marquer traité</button>
            <span v-else class="aide">Traité le {{ formaterDateHeure(d.traitee_le) }}</span>
          </div>
        </li>
      </ul>
    </AccesEquipe>
  </section>
</template>

<style scoped>
.gestion { padding-top: 20px; }
.consigne { max-width: 760px; }
.onglets { display: flex; gap: 6px; overflow-x: auto; margin: 16px 0; padding-bottom: 4px; }
.onglet { padding: 8px 14px; border-radius: 999px; text-decoration: none; color: var(--texte); background: var(--fond-doux); white-space: nowrap; font-weight: 600; }
.onglet.actif { background: var(--primaire); color: #fff; }
.messages { list-style: none; margin: 0; padding: 0; display: grid; gap: 12px; max-width: 860px; }
.un-message { padding: 16px; display: grid; gap: 10px; }
.entete-message { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 12px; }
.pastille { padding: 2px 10px; border-radius: 999px; background: var(--fond-doux); font-size: 0.9rem; }
.texte { margin: 0; white-space: pre-line; }
.photo-demande { max-width: 100%; max-height: 520px; justify-self: start; border-radius: 12px; }
.voir-photo { justify-self: start; }
.actions { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
</style>
