<script setup lang="ts">
import type { Centre } from '~/types/annuaire'

// À imprimer et à coller sur la porte du centre : le code ouvre sa fiche, toujours à jour.
const route = useRoute()
const { appeler } = useApiAnnuaire()
const { nomType, nomCommune, nomService } = await useReferentiel()
const chemin = `/api/v1/centres/${route.params.id}`
const { data, error } = await useAsyncData(`affichette-${route.params.id}`, async () => {
  const [centre, code] = await Promise.all([appeler<Centre>(chemin), appeler<{ adresse: string, qr: string }>(`${chemin}/affichette`)])
  return { centre, code }
})
if (error.value || !data.value) {
  const absent = [404, 422].includes(error.value?.status ?? 404)
  throw createError({ status: absent ? 404 : 503, message: absent ? 'Ce centre n\'est pas dans l\'annuaire' : 'L\'annuaire ne répond pas', fatal: true })
}
const { centre, code } = data.value
useSeoMeta({ title: `Affichette, ${centre.nom}`, robots: 'noindex' })
const imprimer = () => window.print()
</script>

<template>
  <section class="conteneur etroit ecran">
    <div class="consigne">
      <p>Imprimez cette page et collez-la à l'entrée du centre : le code ouvre sa fiche.</p>
      <div class="boutons">
        <button type="button" class="bouton" @click="imprimer">Imprimer</button>
        <NuxtLink :to="`/centre/${centre.id}`" class="bouton bouton-discret">Retour à la fiche</NuxtLink>
      </div>
    </div>
    <article class="affichette" :class="`type-${centre.type}`">
      <p class="bandeau">{{ nomType(centre.type) }}</p>
      <h1>{{ centre.nom }}</h1>
      <p>{{ centre.quartier }}, {{ nomCommune(centre.commune) }}, Bamako</p>
      <p class="telephone">{{ numeroCourt(centre.telephone) }}<template v-if="centre.telephone_2"> / {{ numeroCourt(centre.telephone_2) }}</template></p>
      <img :src="code.qr" alt="Code à scanner pour ouvrir la fiche du centre" width="260" height="260">
      <p><strong>Scannez pour voir nos horaires et nos services</strong></p>
      <p>{{ centre.services.map(nomService).join(', ') }}</p>
      <p class="adresse">{{ code.adresse.replace(/^https?:\/\//, '') }}</p>
      <img src="/marque/yasal-sante.png" alt="Yasal Santé" width="132" height="39" class="marque">
    </article>
  </section>
</template>

<style scoped>
.consigne { margin-bottom: 24px; }
.affichette { display: grid; justify-items: center; gap: 12px; padding: 0 24px 32px; overflow: hidden; border: 2px solid var(--enseigne); border-radius: 20px; background: #fff; text-align: center; }
.affichette p { margin: 0; overflow-wrap: anywhere; }
.affichette .bandeau { justify-self: stretch; margin: 0 -24px 8px; padding: 14px; background: var(--enseigne); color: #fff; font-size: 1.2rem; font-weight: 750; print-color-adjust: exact; -webkit-print-color-adjust: exact; }
.affichette h1 { margin: 0; font-size: clamp(1.8rem, 5vw, 2.6rem); overflow-wrap: anywhere; }
.telephone { font-family: var(--police-titres); font-size: clamp(1.6rem, 5vw, 2.4rem); }
.adresse { color: var(--texte-doux); font-size: 0.85rem; }
.marque { margin-top: 8px; }
@media print {
  .consigne { display: none; }
  .ecran { padding: 0; }
}
</style>
