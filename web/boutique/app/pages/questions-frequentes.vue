<script setup lang="ts">
// Questions fréquentes : les règles de la boutique dites simplement, chacune avec le lien qui
// les détaille. Les chiffres (acompte, validité d'un devis) suivent les réglages de la boutique ;
// les conditions de vente font foi.
useSeoMeta({
  title: 'Questions fréquentes',
  description: 'Livraison, paiement par Orange Money ou Moov Money, tailles, broderie, échanges, commandes des structures : les réponses de Bibou.',
})
const { regles, sms } = await useRegles()
const { numero: numeroWhatsapp } = await useWhatsapp()
const { echangeJours, livraisonOfferteDes } = await useReglagesBoutique()
const reponseEchange = computed(() => {
  const personnalise = 'Un article brodé ou imprimé à votre nom n\'est ni repris ni échangé, sauf défaut ou erreur de notre part.'
  if (echangeJours.value) return `Un article non personnalisé, non porté et dans son emballage peut être échangé, ou donner lieu à un avoir, dans les ${echangeJours.value} jours suivant sa remise. ${personnalise}`
  if (echangeJours.value === 0) return 'Les articles ne sont ni échangés ni repris, sauf défaut ou erreur de notre part.'
  return `Écrivez-nous sur WhatsApp : nous étudions chaque demande pour un article non personnalisé, non porté et dans son emballage. ${personnalise}`
})

interface Reponse { q: string, r: string, lien?: { texte: string, vers: string } }
interface Groupe { titre: string, questions: Reponse[] }

const acompte = computed(() => regles.value?.acompte_pourcent ?? 0)
const groupes = computed<Groupe[]>(() => [
  {
    titre: 'Commander',
    questions: [
      {
        q: 'Faut-il créer un compte pour commander ?',
        r: 'Non. Votre nom et votre numéro de téléphone suffisent : nous vous appelons pour confirmer la commande. Un compte sert à retrouver vos commandes et vos en-têtes de papeterie.',
      },
      {
        q: 'Comment suivre ma commande ?',
        r: sms.value
          ? 'Vous recevez un SMS avec votre lien de suivi, puis un SMS à chaque étape importante. Vos commandes passées sur ce téléphone sont aussi dans « Mes commandes ».'
          : 'Votre lien de suivi vous est donné à la commande : gardez-le ou envoyez-le-vous sur WhatsApp. Vos commandes passées sur ce téléphone sont aussi dans « Mes commandes ».',
        lien: { texte: 'Mes commandes', vers: '/mes-commandes' },
      },
      {
        q: 'Puis-je annuler ?',
        r: 'Oui, depuis votre lien de suivi, tant que nous n\'avons pas confirmé la commande, et tant que l\'acompte d\'un article fait à la demande est attendu.',
        lien: { texte: 'Conditions de vente, article 2', vers: '/conditions' },
      },
    ],
  },
  {
    titre: 'Paiement',
    questions: [
      {
        q: 'Comment payer ?',
        r: 'À la livraison ou au retrait, en espèces, par Orange Money ou par Moov Money. Une fois la commande confirmée, vous pouvez aussi payer en ligne par Orange Money ou Moov Money.',
      },
      ...(acompte.value > 0
        ? [{
            q: 'Pourquoi un acompte ?',
            r: `Un article brodé, imprimé ou personnalisé est fabriqué pour vous : un acompte de ${acompte.value} % est demandé une fois la commande confirmée, et la fabrication commence à sa réception. Il n'est pas remboursable si vous annulez. Le reste se paie à la livraison.`,
            lien: { texte: 'Articles faits à la demande', vers: '/conditions#acompte' },
          }]
        : []),
      {
        q: 'Un code promo s\'applique-t-il à la livraison ?',
        r: 'Non : il s\'applique aux articles, selon les conditions affichées avec lui. Un seul code par commande.',
      },
    ],
  },
  {
    titre: 'Livraison et délais',
    questions: [
      {
        q: 'Livrez-vous chez moi ?',
        r: 'Oui, dans les zones proposées au panier, avec leurs frais. Vous pouvez aussi retirer votre commande à la boutique, sans frais.'
          + (livraisonOfferteDes.value ? ` La livraison est offerte dès ${formaterFcfa(livraisonOfferteDes.value)} d'articles.` : ''),
        lien: { texte: 'Voir mon panier', vers: '/panier' },
      },
      {
        q: 'Quand vais-je recevoir ma commande ?',
        r: 'La date est calculée dans le panier selon le stock, la charge de l\'atelier et votre zone. Un article en stock est prêt dès le lendemain ; un article brodé demande quelques jours de plus. Nous confirmons la date par téléphone.',
      },
      {
        q: 'Un article est épuisé : que faire ?',
        r: 'Vous pouvez le commander quand même : la fiche indique le délai de réapprovisionnement. Vous pouvez aussi nous demander de vous prévenir sur WhatsApp quand il revient.',
      },
    ],
  },
  {
    titre: 'Tailles et broderie',
    questions: [
      {
        q: 'Comment choisir ma taille ?',
        r: 'Le guide des tailles donne les mesures de chaque taille. Sur la fiche, « Quelle taille choisir ? » vous propose une taille à partir de votre tour de poitrine. Votre taille habituelle est ensuite choisie d\'office.',
        lien: { texte: 'Guide des tailles', vers: '/guide-des-tailles' },
      },
      {
        q: 'Que peut-on broder ?',
        r: 'Votre nom et votre fonction sur la poitrine, ou le logo de votre structure. Nous vérifions l\'orthographe avec vous avant de broder.',
        lien: { texte: 'Broderie et logo', vers: '/broderie' },
      },
    ],
  },
  {
    titre: 'Échanges et retours',
    questions: [
      {
        q: 'Puis-je échanger un article ?',
        r: reponseEchange.value,
        lien: { texte: 'Conditions de vente, article 7', vers: '/conditions' },
      },
      {
        q: 'Mon article a un défaut',
        r: 'Prévenez-nous dès que possible sur WhatsApp, avec une photo : l\'article est remplacé ou remboursé.',
      },
    ],
  },
  {
    titre: 'Structures de santé',
    questions: [
      {
        q: 'Habillez-vous toute une équipe ?',
        r: 'Oui : choisissez la tenue, puis un nom et une taille par personne. Pour un devis au prix professionnel, faites une demande : il est valable ' + (regles.value?.validite_devis_jours ?? 30) + ' jours.',
        lien: { texte: 'Habiller toute l\'équipe', vers: '/commande-equipe' },
      },
      {
        q: 'Vendez-vous des médicaments ou du matériel pharmaceutique ?',
        r: 'Non. Ces articles ne sont ni vendus ni affichés avec un prix en ligne : notre pharmacien partenaire les délivre. Demandez-les sur WhatsApp, nous vous mettons en relation.',
      },
    ],
  },
])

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
      <details v-for="q in g.questions" :key="q.q">
        <summary>{{ q.q }}</summary>
        <p>{{ q.r }}</p>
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
