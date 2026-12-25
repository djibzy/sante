<script setup lang="ts">
// Les textes sont dans composables/useQuestions.ts, et dans la gestion pour ceux de l'équipe.
useSeoMeta({
  title: 'Questions fréquentes',
  description: 'Livraison, paiement par Orange Money ou Moov Money, tailles, broderie, échanges, commandes des structures : les réponses de Bibou.',
})
const { numero: numeroWhatsapp } = await useWhatsapp()
const { groupes } = await useQuestions()

// Données structurées : questions et réponses lisibles par les moteurs de recherche.
useHead(() => ({
  script: [{
    type: 'application/ld+json',
    innerHTML: JSON.stringify({
      '@context': 'https://schema.org',
      '@type': 'FAQPage',
      'mainEntity': groupes.value.flatMap(g => g.questions.map(q => ({
        '@type': 'Question', 'name': q.q, 'acceptedAnswer': { '@type': 'Answer', 'text': q.r },
      }))),
    }).replace(/</g, '\\u003c'),
  }],
}))
</script>

<template>
  <section class="conteneur faq">
    <EnteteListe titre="Questions fréquentes" description="Les réponses aux questions qu'on nous pose le plus souvent." />
    <div v-for="g in groupes" :key="g.titre" class="groupe">
      <h2>{{ g.titre }}</h2>
      <details v-for="q in g.questions" :key="q.cle">
        <summary>{{ q.q }}</summary>
        <p class="reponse">{{ q.r }}</p>
        <NuxtLink v-if="q.lien" :to="q.lien.vers">{{ q.lien.texte }}</NuxtLink>
      </details>
    </div>
    <div class="carte autre-question">
      <p><strong>Une autre question ?</strong> Écrivez-nous, nous répondons vite.</p>
      <a v-if="numeroWhatsapp" :href="`https://wa.me/${numeroWhatsapp}?text=${encodeURIComponent('Bonjour Bibou, j\'ai une question.')}`" target="_blank" rel="noopener" class="bouton bouton-sourire">
        Écrire sur WhatsApp
      </a>
      <NuxtLink to="/contact" class="bouton bouton-secondaire">Laisser un message</NuxtLink>
    </div>
  </section>
</template>

<style scoped>
.reponse { white-space: pre-line; }
.faq { max-width: 820px; }
.groupe { margin-top: 28px; }
.groupe h2 { font-size: 1.25rem; margin: 0 0 8px; }
details { border-bottom: 1px solid var(--bordure); padding: 4px 0; }
summary { cursor: pointer; padding: 12px 0; font-weight: 650; min-height: 44px; }
details p { margin: 0 0 8px; }
details a { display: inline-block; margin-bottom: 12px; font-weight: 650; }
.autre-question { margin-top: 32px; padding: 18px; display: flex; flex-wrap: wrap; gap: 12px; align-items: center; justify-content: space-between; }
.autre-question p { margin: 0; }
</style>
