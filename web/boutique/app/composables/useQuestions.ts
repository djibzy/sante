import type { Zone } from '~/types/commandes'

/**
 * Questions fréquentes : les règles de la boutique dites simplement, chacune avec le lien qui les
 * détaille. Les chiffres (acompte, validité d'un devis) suivent les réglages de la boutique ; les
 * conditions de vente font foi. L'équipe remplace, cache ou ajoute une question dans la gestion :
 * la clé (`cle`) dit laquelle.
 */
export interface QuestionDuSite { cle: string, q: string, r: string, lien?: { texte: string, vers: string } }
export interface GroupeDeQuestions { titre: string, questions: QuestionDuSite[] }
export interface QuestionEcrite {
  id: string
  cle: string | null
  groupe: string
  question: string
  reponse: string
  position: number
  est_visible: boolean
}

export async function useQuestions() {
  // Tous les appels partent ensemble : après un premier « await », Nuxt ne saurait plus d'où ils viennent.
  const [{ data: ecrites }, { data: zones }, { regles, sms }, { echangeJours, livraisonOfferteDes }] = await Promise.all([
    useBoutiqueFetch<{ questions: QuestionEcrite[], masquees: string[] }>('/api/v1/questions', { key: 'questions-boutique' }),
    useBoutiqueFetch<Zone[]>('/api/v1/zones-livraison', { key: 'zones-questions' }),
    useRegles(),
    useReglagesBoutique(),
  ])
  const enRegion = computed(() => {
    const loin = (zones.value ?? []).filter(z => z.payee_d_avance).map(z => z.nom)
    return loin.length ? ` Hors de Bamako (${loin.join(', ')}), le colis part par une compagnie de transport une fois la commande payée.` : ''
  })
  const reponseEchange = computed(() => {
    const personnalise = 'Un article brodé ou imprimé à votre nom n\'est ni repris ni échangé, sauf défaut ou erreur de notre part.'
    if (echangeJours.value) return `Un article non personnalisé, non porté et dans son emballage peut être échangé, ou donner lieu à un avoir, dans les ${echangeJours.value} jours suivant sa remise. ${personnalise}`
    if (echangeJours.value === 0) return 'Les articles ne sont ni échangés ni repris, sauf défaut ou erreur de notre part.'
    return `Écrivez-nous sur WhatsApp : nous étudions chaque demande pour un article non personnalisé, non porté et dans son emballage. ${personnalise}`
  })

  const acompte = computed(() => regles.value?.acompte_pourcent ?? 0)
  const livres = computed<GroupeDeQuestions[]>(() => [
    {
      titre: 'Commander',
      questions: [
        {
          cle: 'compte', q: 'Faut-il créer un compte pour commander ?',
          r: 'Non. Votre nom et votre numéro de téléphone suffisent : nous vous appelons pour confirmer la commande. Un compte sert à retrouver vos commandes et vos en-têtes de papeterie.',
        },
        {
          cle: 'suivre', q: 'Comment suivre ma commande ?',
          r: sms.value
            ? 'Vous recevez un SMS avec votre lien de suivi, puis un SMS à chaque étape importante. Vos commandes passées sur ce téléphone sont aussi dans « Mes commandes ».'
            : 'Votre lien de suivi vous est donné à la commande : gardez-le ou envoyez-le-vous sur WhatsApp. Vos commandes passées sur ce téléphone sont aussi dans « Mes commandes ».',
          lien: { texte: 'Mes commandes', vers: '/mes-commandes' },
        },
        {
          cle: 'annuler', q: 'Puis-je annuler ?',
          r: 'Oui, depuis votre lien de suivi, tant que nous n\'avons pas confirmé la commande, et tant que l\'acompte d\'un article fait à la demande est attendu.',
          lien: { texte: 'Conditions de vente, article 2', vers: '/conditions' },
        },
      ],
    },
    {
      titre: 'Paiement',
      questions: [
        {
          cle: 'payer', q: 'Comment payer ?',
          r: 'À la livraison ou au retrait, en espèces, par Orange Money ou par Moov Money. Une carte cadeau se saisit au panier. Une fois la commande confirmée, vous pouvez aussi payer en ligne par Orange Money ou Moov Money.',
        },
        ...(acompte.value > 0
          ? [{
              cle: 'acompte', q: 'Pourquoi un acompte ?',
              r: `Un article brodé, imprimé ou personnalisé est fabriqué pour vous : un acompte de ${acompte.value} % est demandé une fois la commande confirmée, et la fabrication commence à sa réception. Il n'est pas remboursable si vous annulez. Le reste se paie à la livraison.`,
              lien: { texte: 'Articles faits à la demande', vers: '/conditions#acompte' },
            }]
          : []),
        {
          cle: 'code-promo', q: 'Un code promo s\'applique-t-il à la livraison ?',
          r: 'Non : il s\'applique aux articles, selon les conditions affichées avec lui. Un seul code par commande.',
        },
      ],
    },
    {
      titre: 'Livraison et délais',
      questions: [
        {
          cle: 'livraison', q: 'Livrez-vous chez moi ?',
          r: `Oui, dans les zones proposées au panier, avec leurs frais.${enRegion.value} Vous pouvez aussi retirer votre commande à la boutique, sans frais.`
            + (livraisonOfferteDes.value ? ` La livraison est offerte dès ${formaterFcfa(livraisonOfferteDes.value)} d'articles.` : ''),
          lien: { texte: 'Voir mon panier', vers: '/panier' },
        },
        {
          cle: 'delai', q: 'Quand vais-je recevoir ma commande ?',
          r: 'La date est calculée dans le panier selon le stock, la charge de l\'atelier et votre zone. Un article en stock est prêt dès le lendemain ; un article brodé demande quelques jours de plus. Nous confirmons la date par téléphone.',
        },
        {
          cle: 'epuise', q: 'Un article est épuisé : que faire ?',
          r: 'Vous pouvez le commander quand même : la fiche indique le délai de réapprovisionnement. Vous pouvez aussi nous demander de vous prévenir sur WhatsApp quand il revient.',
        },
      ],
    },
    {
      titre: 'Tailles et broderie',
      questions: [
        {
          cle: 'taille', q: 'Comment choisir ma taille ?',
          r: 'Le guide des tailles donne les mesures de chaque taille. Sur la fiche, « Quelle taille choisir ? » vous propose une taille à partir de votre tour de poitrine. Votre taille habituelle est ensuite choisie d\'office.',
          lien: { texte: 'Guide des tailles', vers: '/guide-des-tailles' },
        },
        {
          cle: 'broderie', q: 'Que peut-on broder ?',
          r: 'Votre nom et votre fonction sur la poitrine, 30 signes par ligne, avec le fil et l\'écriture de votre choix, ou le logo de votre structure. Nous vérifions l\'orthographe avec vous avant de broder.',
          lien: { texte: 'Broderie et logo', vers: '/broderie' },
        },
      ],
    },
    {
      titre: 'Échanges et retours',
      questions: [
        {
          cle: 'echange', q: 'Puis-je échanger un article ?',
          r: reponseEchange.value,
          lien: { texte: 'Conditions de vente, article 7', vers: '/conditions' },
        },
        {
          cle: 'defaut', q: 'Mon article a un défaut',
          r: 'Prévenez-nous dès que possible sur WhatsApp, avec une photo : l\'article est remplacé ou remboursé.',
        },
      ],
    },
    {
      titre: 'Structures de santé',
      questions: [
        {
          cle: 'equipe', q: 'Habillez-vous toute une équipe ?',
          r: 'Oui : choisissez la tenue, puis un nom et une taille par personne. Pour un devis au prix professionnel, faites une demande : il est valable ' + (regles.value?.validite_devis_jours ?? 30) + ' jours.',
          lien: { texte: 'Habiller toute l\'équipe', vers: '/commande-equipe' },
        },
        {
          cle: 'pharmacie', q: 'Vendez-vous des médicaments ou du matériel pharmaceutique ?',
          r: 'Non. Ces articles ne sont ni vendus ni affichés avec un prix en ligne : notre pharmacien partenaire les délivre. Demandez-les sur WhatsApp, nous vous mettons en relation.',
        },
      ],
    },
  ])

  /** Ce que lit le client : les textes de l'équipe remplacent ou complètent ceux du site. */
  const groupes = computed<GroupeDeQuestions[]>(() => {
    const liste = ecrites.value?.questions ?? []
    const cachees = new Set(ecrites.value?.masquees ?? [])
    const resultat = livres.value.map(g => ({
      titre: g.titre,
      questions: g.questions.filter(q => !cachees.has(q.cle)).map((q) => {
        const nouvelle = liste.find(e => e.cle === q.cle)
        return nouvelle ? { ...q, q: nouvelle.question, r: nouvelle.reponse } : q
      }),
    }))
    const connues = new Set(livres.value.flatMap(g => g.questions.map(q => q.cle)))
    for (const e of liste) {
      if (e.cle && connues.has(e.cle)) continue
      let groupe = resultat.find(g => g.titre === e.groupe)
      if (!groupe) resultat.push(groupe = { titre: e.groupe, questions: [] })
      groupe.questions.push({ cle: e.id, q: e.question, r: e.reponse })
    }
    return resultat.filter(g => g.questions.length)
  })

  return { livres, groupes }
}
