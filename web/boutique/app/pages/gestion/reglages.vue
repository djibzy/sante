<script setup lang="ts">
// Réglages du propriétaire : le numéro WhatsApp affiché partout dans la boutique, les réseaux sociaux, la livraison
// offerte et les échanges, le prix du logo du client, et le catalogue d'essai du mode aperçu. L'API refuse ces changements à toute
// autre personne, même avec un poste qui a toutes les autorisations.
useSeoMeta({ title: 'Réglages', robots: 'noindex' })
const config = useRuntimeConfig()
const { appeler } = useApiBoutique()
const { verifie, autorise } = useEquipe()
const { moi, estProprietaire } = useDroits()
const { etat: simulation } = useSimulation()
const { numero } = await useWhatsapp()
const parDefaut = computed(() => String(config.public.whatsapp ?? ''))

const saisie = ref('')
const erreur = ref('')
const enregistre = ref(false)
const envoi = ref(false)
watch(numero, (n) => { if (!saisie.value && n) saisie.value = `+${n}` }, { immediate: true })

async function enregistrer(valeur: string) {
  envoi.value = true
  enregistre.value = false
  try {
    await appeler('/api/v1/admin/reglages', { method: 'PUT', body: { whatsapp: valeur.trim() || null } })
    await refreshNuxtData(CLE_REGLAGES)
    saisie.value = numero.value ? `+${numero.value}` : ''
    erreur.value = ''
    enregistre.value = true
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    envoi.value = false
  }
}
</script>

<template>
  <section class="conteneur reglages">
    <AccesEquipe>
      <h1>Réglages de la boutique</h1>
      <p v-if="!moi" class="aide">Chargement…</p>
      <div v-else-if="!estProprietaire" class="carte refus">
        <p>Ces réglages sont réservés au propriétaire de la boutique.</p>
      </div>
      <template v-else-if="verifie && autorise">
        <form class="carte bloc" @submit.prevent="enregistrer(saisie)">
          <h2>Numéro WhatsApp</h2>
          <p class="aide">
            Le numéro des boutons WhatsApp : en-tête, accueil, fiches produits, broderie et pied de
            page. Il change sur le site dès l'enregistrement.
          </p>
          <div class="champ">
            <label for="numero-whatsapp">Numéro (avec ou sans +223)</label>
            <input id="numero-whatsapp" v-model="saisie" type="tel" inputmode="tel" autocomplete="off" placeholder="76 00 00 00">
          </div>
          <p class="aide">
            Numéro de la configuration du serveur :
            {{ parDefaut ? formaterTelephone(`+${parDefaut}`) : 'aucun' }}.
            Videz le champ pour y revenir.
          </p>
          <p v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</p>
          <p v-if="enregistre" class="alerte alerte-succes" role="status">
            {{ numero ? `Numéro enregistré : ${formaterTelephone(`+${numero}`)}.` : 'Aucun numéro : les boutons WhatsApp sont masqués.' }}
          </p>
          <button type="submit" class="bouton bouton-secondaire" :disabled="envoi">Enregistrer le numéro</button>
        </form>
        <ReglesDeVente />
        <ReglageParrainage />
        <AdresseBoutique />
        <ReseauxSociaux />
        <PrixDesLogos />
        <ArticlesDuKit />
        <CatalogueEssai v-if="!simulation" />
        <RappelJuridique />
      </template>
    </AccesEquipe>
  </section>
</template>

<style scoped>
.reglages { padding-top: 20px; }
.reglages h1 { margin: 0 0 12px; }
.refus { padding: 18px; }
.bloc { padding: 18px; display: grid; gap: 10px; max-width: 640px; }
.bloc h2 { margin: 0; font-size: 1.1rem; }
.bloc .aide, .bloc .champ { margin: 0; }
.bloc .bouton { justify-self: start; }
</style>
