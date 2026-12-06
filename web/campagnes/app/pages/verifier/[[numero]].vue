<script setup lang="ts">
import type { AttestationVerifiee } from '~/types/campagnes'

// Vérifier une attestation de bénévole, sans compte : le QR code imprimé mène ici. La page ne dit
// que ce que le papier montre déjà (campagne, date, prénom et initiale du nom).
useSeoMeta({ title: 'Vérifier une attestation', robots: 'noindex, nofollow' })
const route = useRoute()
const { appeler } = useApiCampagnes()
const saisie = ref(String(route.params.numero ?? '').toUpperCase())
const resultat = ref<AttestationVerifiee | null>(null)
const inconnue = ref(false)
const erreur = ref('')
const envoi = ref(false)

async function verifier() {
  const numero = saisie.value.trim().toUpperCase()
  resultat.value = null
  inconnue.value = false
  erreur.value = ''
  if (!numero) return
  envoi.value = true
  try {
    resultat.value = await appeler<AttestationVerifiee>(`/api/v1/attestations/${encodeURIComponent(numero)}`)
    if (route.params.numero !== numero) await navigateTo(`/verifier/${numero}`, { replace: true })
  } catch (e) {
    if ((e as { status?: number }).status === 404) inconnue.value = true
    else erreur.value = messageApi(e)
  } finally {
    envoi.value = false
  }
}
onMounted(() => { if (saisie.value) verifier() })
</script>

<template>
  <section class="conteneur etroit">
    <h1>Vérifier une attestation</h1>
    <p class="rappel">Le numéro est imprimé en haut à droite de l'attestation, sous la forme AT-101-3F9A2C71.</p>
    <form class="recherche" @submit.prevent="verifier">
      <label for="numero" class="visuellement-cache">Numéro de l'attestation</label>
      <input id="numero" v-model="saisie" required maxlength="24" autocomplete="off" placeholder="AT-101-3F9A2C71" spellcheck="false">
      <button type="submit" class="bouton" :disabled="envoi">Vérifier</button>
    </form>
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <p v-if="inconnue" class="alerte alerte-erreur" role="alert">
      Aucune attestation ne porte ce numéro. Vérifiez la saisie ; une attestation sans numéro
      retrouvé ici n'a pas été émise par l'outil de la campagne.
    </p>
    <article
      v-if="resultat" class="carte fiche verifiee" role="status"
      :style="resultat.identite.couleur ? { '--campagne': resultat.identite.couleur } : undefined"
    >
      <p class="sceau">✓ Attestation authentique</p>
      <p class="numero">{{ resultat.numero }}</p>
      <dl>
        <div><dt>Délivrée par</dt><dd>{{ resultat.emetteur }}</dd></div>
        <div>
          <dt>Bénévole</dt>
          <dd>{{ resultat.titulaire || 'Nom effacé à la demande de la personne ou à la fin de conservation' }}</dd>
        </div>
        <div>
          <dt>Campagne</dt>
          <dd>
            « {{ resultat.campagne }} » ({{ resultat.reference }})<template v-if="resultat.periode">, {{ resultat.periode }}</template><template v-if="resultat.commune">, à {{ resultat.commune }}</template>
            <span v-if="resultat.identite.slogan" class="slogan">{{ resultat.identite.slogan }}</span>
          </dd>
        </div>
        <div><dt>Dernière remise</dt><dd>{{ formaterDate(resultat.emise_le) }}</dd></div>
      </dl>
      <p class="aide">
        Seuls le prénom et l'initiale du nom sont montrés ici : comparez-les avec le document présenté.
        Les missions et les heures figurent sur l'attestation elle-même.
      </p>
    </article>
  </section>
</template>

<style scoped>
.etroit { max-width: 640px; }
.recherche { display: flex; flex-wrap: wrap; gap: 8px; margin: 12px 0 16px; }
.recherche input {
  flex: 1 1 220px; min-height: 44px; padding: 0 0.9em; border: 1.5px solid var(--bordure);
  border-radius: 10px; font: inherit; letter-spacing: 0.04em; text-transform: uppercase;
}
.verifiee { --campagne: var(--primaire); border-top: 6px solid var(--campagne); }
.sceau { margin: 0; color: var(--succes); font-weight: 800; font-size: 1.2rem; }
.numero { margin: 2px 0 12px; font-family: ui-monospace, monospace; color: var(--texte-doux); }
dl { display: grid; gap: 10px; margin: 0 0 12px; }
dl div { display: grid; grid-template-columns: minmax(110px, 30%) 1fr; gap: 10px; }
dt { color: var(--texte-doux); }
dd { margin: 0; font-weight: 600; }
.slogan { display: block; margin-top: 2px; color: var(--campagne); }
</style>
