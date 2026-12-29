<script setup lang="ts">
import type { PageAvis } from '~/types/avis'
import { formaterNote } from '~/types/avis'
import type { CouleurFil, Ecriture } from '~/utils/broderie'
import type { EnTete, EnTeteGarde, Metier, PageProduits, ProduitDetail, ProduitResume } from '~/types/catalogue'
import type { LogoChoisi } from '~/utils/logos'

const route = useRoute()
const { numero: numeroWhatsapp } = await useWhatsapp()
const { data: produit, error: erreurProduit } = await useBoutiqueFetch<ProduitDetail>(
  () => `/api/v1/produits/${String(route.params.slug)}`,
)
if (!produit.value) {
  // 503 : hors ligne, fiche pas encore enregistrée sur l'appareil.
  const statusCode = erreurProduit.value?.statusCode === 503 ? 503 : 404
  throw createError({ statusCode, statusMessage: 'Produit introuvable', fatal: true })
}
const { data: metiers } = await useBoutiqueFetch<Metier[]>('/api/v1/metiers')
const { data: voisins } = await useBoutiqueFetch<PageProduits>('/api/v1/produits', {
  query: { rayon: produit.value.rayon_slug, par_page: 5 },
})
const suggestions = computed(() => (voisins.value?.elements ?? []).filter(p => p.slug !== produit.value?.slug).slice(0, 4))
// « Souvent pris ensemble » : articles d'autres rayons qui complètent celui-ci (même collection,
// mêmes métiers), à prendre d'un geste.
const { data: complements } = await useBoutiqueFetch<ProduitResume[]>(
  () => `/api/v1/produits/${String(route.params.slug)}/complements`,
)
const { data: avis } = await useBoutiqueFetch<PageAvis>(
  () => `/api/v1/produits/${String(route.params.slug)}/avis`, { query: { par_page: 5 } },
)

// Choix en deux temps, comme en boutique : la couleur, puis la taille. La couleur peut venir
// de la page « Explorer » (?couleur=…).
const demandee = typeof route.query.couleur === 'string' ? route.query.couleur : null
const couleur = ref<string | null>(
  produit.value.couleurs.find(c => c.nom === demandee)?.nom ?? produit.value.couleurs[0]?.nom ?? null,
)
const taille = ref<string | null>(null)
// Variantes sans couleur ni taille (papeterie : simple, dupliqué…) : choisies par leur nom.
const formats = computed(() => produit.value && !produit.value.couleurs.length && !produit.value.tailles.length ? produit.value.variantes : [])
const format = ref<string | null>(formats.value[0]?.id ?? null)
const variante = computed(() => formats.value.length ? formats.value.find(v => v.id === format.value) : produit.value?.variantes.find(v =>
  (v.couleur ?? null) === (produit.value!.couleurs.length ? couleur.value : null)
  && (v.taille ?? null) === (produit.value!.tailles.length ? taille.value : null)))
const teinte = computed(() => produit.value?.couleurs.find(c => c.nom === couleur.value)?.hex ?? TEINTES_OBJETS[formeArticle(produit.value?.rayon_slug ?? '', produit.value?.slug ?? '') ?? ''] ?? null)
const tailleDisponible = (t: string) => produit.value!.variantes.some(v => v.taille === t && (!couleur.value || v.couleur === couleur.value))
const prix = computed(() => variante.value?.prix ?? produit.value?.prix_public ?? null)
const remise = computed(() => {
  const avant = produit.value?.prix_avant_promo
  return avant && prix.value ? Math.round((1 - prix.value / avant) * 100) : null
})
const finPromo = computed(() => phraseFinPromo(produit.value?.promo_jusqu_au))
// Prix dégressifs : le prix de la pièce à chaque palier de quantité (le serveur fait foi au panier).
const paliers = computed(() => (produit.value?.paliers ?? []).map(p => ({
  ...p, prix: prix.value === null ? null : prix.value - Math.round(prix.value * p.remise_pourcent / 100),
})))
const metiersDuProduit = computed(() => (metiers.value ?? []).filter(m => produit.value?.metiers.includes(m.slug)))
const quantite = ref(1)
const personnalisation = ref('')
const fil = ref<CouleurFil | null>(null)
const ecriture = ref<Ecriture | null>(null)
// Un badge se grave : le texte le dit, et il n'y a ni fil ni écriture à choisir.
const grave = computed(() => seGrave(produit.value!.rayon_slug, produit.value!.slug))
const logo = ref<LogoChoisi | null>(null)
const ajoute = ref(false)
const erreur = ref('')
const { ajouter } = usePanier()
const { ouvrir: ouvrirTiroir } = useTiroirPanier()
const adresse = useAdresseImage()
// La photo suit la couleur choisie, quand l'équipe a indiqué la couleur de ses photos. Sans
// photo de cette couleur, l'article est dessiné dans sa couleur (photo = -1) plutôt que montré
// dans une autre ; les vignettes restent là pour voir les autres photos.
const photoDeLaCouleur = (nom: string | null) => produit.value?.images.findIndex(i => !!nom && i.couleur === nom) ?? -1
function photoPour(nom: string | null): number {
  const indice = photoDeLaCouleur(nom)
  if (indice >= 0) return indice
  const premiere = produit.value?.images[0]
  return premiere?.couleur && premiere.couleur !== nom ? -1 : 0
}
const photo = ref(photoPour(couleur.value))
const visionneuse = ref(false) // photos en plein écran
const photoAbsente = ref(false) // hors ligne, photo pas encore vue : le dessin la remplace
watch(photo, () => { photoAbsente.value = false })
watch(couleur, (nom) => { photo.value = photoPour(nom) })
const forme = computed(() => formeArticle(produit.value!.rayon_slug, produit.value!.slug))
// Essayer l'article avec d'autres pièces, dans la couleur choisie.
// L'article porté par le mannequin photographié, dans la couleur choisie : c'est là que le nom et
// le logo se posent, sur la poitrine. Sans photo de l'article, c'est la première image ; avec des
// photos, une vignette de plus, choisie d'office dès qu'un logo ou un nom est à montrer.
const porte = computed(() => {
  const portees = teinte.value ? piecesDeLArticle(forme.value) : null
  if (!portees) return null
  return Object.fromEntries(Object.entries(portees).map(([cle, f]) => [cle, { forme: f, hex: teinte.value!, couleur: couleur.value }]))
})
const enPied = ref(false)
const outil = computed(() => outilDuProduit(produit.value!.modeles_outil))
const ouvreOutil = useOutilsOuverts(true) // article en ligne : le publier suffit
// Un article pour femme ou pour homme se voit sur le bon mannequin ; mixte, au choix du visiteur.
const modele = computed(() => {
  const genre = produit.value?.genre
  return genre === 'femme' || genre === 'homme' ? genre : undefined
})
const cadrage = computed(() => {
  if (enPied.value) return 'pied'
  // Une tenue complète se voit en pied, sauf quand on regarde sa broderie.
  const seul = cadrageDeLArticle(forme.value)
  return seul === 'pied' && (logo.value || personnalisation.value.trim()) ? 'buste' : seul
})
const SUR_MANNEQUIN = -1
const surMannequin = computed(() => !!porte.value && (!produit.value?.images[photo.value] || photoAbsente.value))
const composer = computed(() => {
  const piece = forme.value ? PIECE_DE_FORME[forme.value] : undefined
  if (!piece) return null
  return { path: '/composer', query: { [piece]: produit.value!.slug, [`${piece}_couleur`]: couleur.value ?? undefined } }
})

// Taille habituelle, par rayon (blouses, pantalons, chaussures…), gardée sur ce téléphone :
// proposée d'office la fois suivante, si elle existe dans cet article et cette couleur.
const CLE_TAILLES = 'bibou-tailles'
const habituelle = ref<string | null>(null)
function taillesRetenues(): Record<string, string> {
  try {
    return JSON.parse(localStorage.getItem(CLE_TAILLES) ?? '{}') as Record<string, string>
  } catch {
    return {}
  }
}
// Papeterie : l'en-tête à imprimer, gardé sur l'appareil pour la commande suivante, et le
// premier numéro d'un carnet numéroté (le serveur calcule la plage).
const CLE_EN_TETE = 'bibou-en-tete'
const enTete = reactive<EnTete>({ structure: '', adresse: null, telephone: null, email: null, prescripteur: null, qualification: null, numero_ordre: null })
const premierNumero = ref<number | null>(null)
const plage = computed(() => {
  const feuillets = produit.value?.feuillets_numerotes
  if (!feuillets) return null
  const debut = Math.max(1, Math.round(premierNumero.value || 1))
  return [debut, debut + Math.max(1, Math.round(quantite.value) || 1) * feuillets - 1] as const
})
function enTetePropre(): EnTete {
  const propre = (v: string | null) => (v ?? '').trim().replace(/\s+/g, ' ') || null
  return {
    structure: propre(enTete.structure) ?? '', adresse: propre(enTete.adresse), telephone: propre(enTete.telephone),
    email: propre(enTete.email), prescripteur: propre(enTete.prescripteur), qualification: propre(enTete.qualification),
    numero_ordre: propre(enTete.numero_ordre),
  }
}
// Avec un compte : les en-têtes déjà commandés, à reprendre d'un geste, avec le numéro qui suit
// la dernière série de ce carnet.
const { utilisateur, attendre } = useSession()
const { appeler } = useApiBoutique()
const enTetesGardes = ref<EnTeteGarde[]>([])
const memeTexte = (a: string | null, b: string | null) => (a ?? '').trim().toLocaleLowerCase('fr') === (b ?? '').trim().toLocaleLowerCase('fr')
function reprendreEnTete(garde: EnTeteGarde) {
  Object.assign(enTete, garde.en_tete)
  const suivant = garde.prochains_numeros[produit.value!.id]
  if (suivant) premierNumero.value = suivant
}
const enTeteRepris = (garde: EnTeteGarde) => memeTexte(garde.en_tete.structure, enTete.structure)
  && memeTexte(garde.en_tete.prescripteur, enTete.prescripteur)
async function chargerEnTetesGardes() {
  if (!produit.value?.en_tete) return
  await attendre()
  if (!utilisateur.value) return
  try {
    enTetesGardes.value = await appeler<EnTeteGarde[]>('/api/v1/mes-en-tetes')
  } catch {
    return // la saisie reste possible à la main
  }
  // L'en-tête gardé sur l'appareil est déjà là : on propose seulement le numéro qui suit.
  const deja = enTetesGardes.value.find(enTeteRepris)
  if (deja && premierNumero.value === null) premierNumero.value = deja.prochains_numeros[produit.value.id] ?? null
  else if (!deja && !enTete.structure && enTetesGardes.value[0]) reprendreEnTete(enTetesGardes.value[0])
}

function motifEnTete(): string | null {
  const p = produit.value!
  if (!p.en_tete) return null
  const e = enTetePropre()
  if (e.structure.length < 2) return 'Indiquez le nom de la structure à imprimer.'
  if (p.en_tete === 'prescripteur' && (!e.prescripteur || !e.numero_ordre)) return "Indiquez le prescripteur et son numéro d'inscription à l'Ordre."
  return null
}
function retenirTaille(rayon: string, choisie: string) {
  try {
    localStorage.setItem(CLE_TAILLES, JSON.stringify({ ...taillesRetenues(), [rayon]: choisie }))
  } catch { /* navigation privée : rien de grave */ }
}
const { retenir: retenirVu } = useVusRecemment()
// Le nom écrit à l'accueil arrive déjà dans le texte à broder ; le client peut le changer ou l'effacer.
const { texte: nomBrode, restaurer: restaurerNom } = useNomBrode()
const nomRepris = ref(false)
onMounted(() => {
  restaurerNom()
  if (produit.value!.personnalisable && !personnalisation.value && nomBrode.value) {
    personnalisation.value = nomBrode.value
    nomRepris.value = true
  }
  retenirVu(produit.value!.slug)
  try {
    const garde = JSON.parse(localStorage.getItem(CLE_EN_TETE) ?? 'null') as Partial<EnTete> | null
    if (garde && produit.value?.en_tete) Object.assign(enTete, garde)
  } catch { /* rien de gardé */ }
  chargerEnTetesGardes()
  const retenue = taillesRetenues()[produit.value!.rayon_slug]
  if (retenue && !taille.value && produit.value!.tailles.includes(retenue) && tailleDisponible(retenue)) {
    taille.value = retenue
    habituelle.value = retenue
  }
})

// Un logo choisi ou un nom écrit se regarde sur le mannequin, même si l'article a des photos : sur
// une photo quelconque, on ne sait pas où tombe la poitrine.
watch([logo, personnalisation], ([nouveauLogo, texte], [ancienLogo, ancien]) => {
  if (porte.value && ((nouveauLogo && nouveauLogo !== ancienLogo) || (texte.trim() && texte !== ancien && texte !== nomBrode.value))) {
    photo.value = SUR_MANNEQUIN
    enPied.value = false
  }
})
const libellePorte = computed(() => {
  const p = produit.value!
  const brode = [personnalisation.value.trim() && `${grave.value ? 'gravé' : 'brodé'} « ${personnalisation.value.trim()} »`, logo.value && `avec votre logo (${libelleEmplacement(logo.value.emplacement)})`].filter(Boolean)
  return [`${p.nom}, ${couleur.value}, sur mannequin`, ...brode].join(', ')
})
const dessinVisible = computed(() => !!forme.value && !!teinte.value && (!produit.value?.images[photo.value] || photoAbsente.value))
// Article dessiné, sans mannequin (T-shirt) : le logo du client se pose sur le dessin.
const apercuLogo = computed(() => {
  if (!logo.value || !produit.value?.personnalisable || !dessinVisible.value || surMannequin.value) return null
  return { adresse: logo.value.apercu, emplacement: logo.value.emplacement }
})

// Barre d'achat fixe en bas du téléphone : le prix et le bouton restent sous le pouce. Sans taille
// choisie, elle ramène au choix de la taille.
const choixTaille = ref<HTMLElement | null>(null)
function ajouterDepuisLaBarre() {
  const p = produit.value!
  if (p.variantes.length && !variante.value) {
    erreur.value = p.tailles.length ? 'Choisissez votre taille.' : 'Choisissez une couleur.'
    choixTaille.value?.scrollIntoView({ behavior: 'smooth', block: 'center' })
    return
  }
  ajouterAuPanier()
}
const resumeChoix = computed(() => formats.value.length ? variante.value?.libelle ?? '' : [couleur.value, taille.value].filter(Boolean).join(' · '))

function ajouterAuPanier() {
  const p = produit.value!
  if (p.variantes.length && !variante.value) {
    erreur.value = p.tailles.length ? 'Choisissez votre taille.' : 'Choisissez une couleur.'
    return
  }
  const manque = motifEnTete()
  if (manque) {
    erreur.value = manque
    return
  }
  if (p.en_tete) {
    try { localStorage.setItem(CLE_EN_TETE, JSON.stringify(enTetePropre())) } catch { /* navigation privée */ }
  }
  ajouter({
    produit_id: p.id,
    variante_id: variante.value?.id ?? null,
    quantite: Math.max(1, Math.min(500, Math.round(quantite.value) || 1)),
    personnalisation: p.personnalisable ? personnalisation.value.trim() || null : null,
    fil: grave.value ? null : fil.value,
    ecriture: grave.value ? null : ecriture.value,
    couleur: couleur.value,
    couleur_hex: teinte.value,
    logo: p.personnalisable ? logo.value?.jeton ?? null : null,
    emplacement_logo: p.personnalisable && logo.value ? logo.value.emplacement : null,
    logo_vignette: p.personnalisable ? logo.value?.vignette ?? null : null,
    slug: p.slug,
    nom: p.nom,
    variante: variante.value?.libelle ?? null,
    rayon_slug: p.rayon_slug,
    prix_indicatif: prix.value,
    en_tete: p.en_tete ? enTetePropre() : null,
    numero_debut: plage.value ? plage.value[0] : null,
  })
  if (taille.value) retenirTaille(p.rayon_slug, taille.value)
  ajoute.value = true
  ouvrirTiroir({ slug: p.slug, nom: p.nom, variante: variante.value?.libelle ?? null, quantite: Math.max(1, Math.round(quantite.value) || 1) })
}
watch([couleur, taille, quantite, personnalisation, fil, ecriture, logo, enTete, premierNumero], () => {
  ajoute.value = false
  erreur.value = ''
})
watch(couleur, () => {
  if (taille.value && !tailleDisponible(taille.value)) taille.value = null
})

const lienWhatsapp = computed(() => {
  const p = produit.value!
  const choix = variante.value ? ` (${variante.value.libelle})` : ''
  const objet = p.vendable_en_ligne ? "j'ai une question sur" : 'je souhaite obtenir'
  const texte = `Bonjour, ${objet} : ${p.nom}${choix}. Référence : ${variante.value?.sku ?? p.slug}.`
  return `https://wa.me/${numeroWhatsapp.value}?text=${encodeURIComponent(texte)}`
})
// Fait à la demande : acompte non remboursable, demandé après la confirmation par téléphone.
const acompte = computed(() => {
  const p = produit.value!
  if (!p.acompte_pourcent) return null
  if (p.acompte_toujours) {
    return `Fait à la demande : un acompte de ${p.acompte_pourcent} % vous est demandé une fois la commande confirmée. La fabrication commence à sa réception ; il n'est pas remboursable si vous annulez.`
  }
  if (logo.value) {
    return `Avec votre logo, l'article est fait pour vous : acompte de ${p.acompte_pourcent} % à la confirmation, non remboursable si vous annulez.`
  }
  if (personnalisation.value.trim()) {
    return `Avec votre texte, l'article est fait pour vous : acompte de ${p.acompte_pourcent} % à la confirmation, non remboursable si vous annulez.`
  }
  return null
})
// Stock réel de l'article vendu tel quel : celui de la variante choisie, ou du produit sans
// variante. Vide si le stock n'est pas tenu (fait à la demande, inventaire pas encore saisi).
const etatStock = computed(() => {
  const p = produit.value!
  return p.variantes.length ? variante.value ?? null : p
})
const precisionStock = computed(() => {
  if (!variante.value) return ''
  if (taille.value) return ` en ${produit.value!.rayon_slug === 'chaussures' ? 'pointure' : 'taille'} ${taille.value}`
  return couleur.value ? ` en ${couleur.value}` : ''
})
const phraseStock = computed(() => phraseDisponibilite(
  etatStock.value?.disponibilite, etatStock.value?.restant, produit.value!.delai_jours, precisionStock.value,
))
function epuiseTaille(t: string): boolean {
  const memes = produit.value!.variantes.filter(v => v.taille === t && (!couleur.value || v.couleur === couleur.value))
  return memes.length > 0 && memes.every(v => v.disponibilite === 'epuise')
}
const lienRetourEnStock = computed(() => {
  if (etatStock.value?.disponibilite !== 'epuise' || !numeroWhatsapp.value) return null
  const p = produit.value!
  return lienPrevenir(numeroWhatsapp.value, p.nom, variante.value?.libelle ?? null, variante.value?.sku ?? p.slug)
})
const delai = computed(() => {
  const p = produit.value!
  if (p.fabrique_sur_commande) return `${grave.value ? 'Gravé' : p.personnalisable ? 'Brodé' : 'Fabriqué'} pour vous à Bamako : comptez ${p.delai_jours} jours. La date exacte vous est donnée à la commande.`
  if (phraseStock.value) return 'La date exacte de votre commande vous est donnée dans le panier.'
  return `En stock, ou sous ${p.delai_jours} jours. La date exacte vous est donnée dans le panier.`
})

// Épuisé partout (stock tenu) : commandable avec un délai, « BackOrder » pour les moteurs.
function toutEpuise(p: ProduitDetail): boolean {
  return p.variantes.length ? p.variantes.every(v => v.disponibilite === 'epuise') : p.disponibilite === 'epuise'
}

// Adresses absolues (partages, moteurs de recherche), définies avant leur premier usage.
const origine = useRequestURL().origin
const absolue = (url: string) => (adresse(url).startsWith('http') ? adresse(url) : `${origine}${adresse(url)}`)

useSeoMeta({
  title: () => produit.value?.nom ?? 'Produit',
  description: () => produit.value?.resume,
  ogTitle: () => produit.value?.nom,
  ogDescription: () => produit.value?.resume,
  ogImage: () => (produit.value?.images[0] ? absolue(produit.value.images[0].url) : undefined),
})

// Une seule adresse pour les moteurs de recherche, quelle que soit la couleur choisie.
useHead(() => ({ link: [{ rel: 'canonical', href: `${origine}/produits/${produit.value?.slug ?? ''}` }] }))

// Données structurées (schema.org) : prix et note moyenne visibles dans les moteurs de recherche.
useHead(() => {
  const p = produit.value
  if (!p?.vendable_en_ligne || p.prix_public === null) return {}
  const donnees: Record<string, unknown> = {
    '@context': 'https://schema.org',
    '@type': 'Product',
    name: p.nom,
    description: p.resume,
    sku: p.slug,
    brand: { '@type': 'Brand', name: 'Bibou' },
    image: p.images.map(i => absolue(i.url)),
    offers: { '@type': 'Offer', price: p.prix_public, priceCurrency: 'XOF', availability: `https://schema.org/${toutEpuise(p) ? 'BackOrder' : 'InStock'}` },
  }
  if (p.nombre_avis && p.note_moyenne) {
    donnees.aggregateRating = {
      '@type': 'AggregateRating', ratingValue: p.note_moyenne, reviewCount: p.nombre_avis, bestRating: 5, worstRating: 1,
    }
  }
  // « < » échappé : aucun texte du catalogue ne peut refermer la balise script.
  return { script: [{ type: 'application/ld+json', innerHTML: JSON.stringify(donnees).replace(/</g, '\\u003c') }] }
})
</script>

<template>
  <section v-if="produit" class="conteneur fiche">
    <nav class="fil" aria-label="Fil d'Ariane">
      <NuxtLink to="/">Accueil</NuxtLink> /
      <NuxtLink :to="`/rayons/${produit.rayon_slug}`">{{ produit.rayon_nom }}</NuxtLink>
    </nav>

    <div class="colonnes">
      <div class="visuel">
        <button
          v-if="produit.images[photo] && !photoAbsente" type="button" class="agrandir"
          :aria-label="`Agrandir la photo : ${produit.images[photo]!.texte_alternatif}`" @click="visionneuse = true"
        >
          <img :src="adresse(produit.images[photo]!.url)" :alt="produit.images[photo]!.texte_alternatif" @error="photoAbsente = true">
          <span class="loupe" aria-hidden="true"><svg width="18" height="18" viewBox="0 0 24 24"><circle cx="10.5" cy="10.5" r="6.5" /><path d="M15.5 15.5L21 21M10.5 7.5v6M7.5 10.5h6" /></svg></span>
        </button>
        <template v-else-if="porte">
          <Mannequin
            v-bind="porte" :genre="modele" :cadrage="cadrage" :libelle="libellePorte" :nom="produit.personnalisable ? personnalisation : null" :fil="fil" :ecriture="ecriture"
            :logo="produit.personnalisable ? logo?.apercu : null" :emplacement="logo?.emplacement"
          />
          <ChoixGenre v-if="!modele" class="genre" />
          <button v-if="logo?.emplacement !== 'dos'" type="button" class="recadrer" :aria-pressed="enPied" @click="enPied = !enPied">{{ enPied ? 'De près' : 'En pied' }}</button>
        </template>
        <IllustrationArticle
          v-else-if="forme && teinte" :forme="forme" :hex="teinte" :couleur="couleur"
          :brode="produit.personnalisable" fond :libelle="`${produit.nom}, ${couleur}`"
        />
        <ChartePictogramme v-else :type="produit.rayon_slug" :taille="150" :teinte="teinte" />
        <span class="badges">
          <span v-if="produit.est_essai" class="badge badge-essai" title="Visible par vous seul, en mode aperçu">Essai</span>
          <span v-if="produit.a_publier" class="badge badge-essai" title="Visible par vous seul, en mode aperçu">À publier</span>
          <span v-if="produit.est_nouveau" class="badge">Nouveau</span>
          <span v-if="remise" class="badge badge-promo">−{{ remise }} %</span>
        </span>
        <template v-if="apercuLogo">
          <img :src="apercuLogo.adresse" alt="" class="apercu-logo" :class="`logo-${apercuLogo.emplacement}`" aria-hidden="true">
        </template>
        <BoutonFavori :slug="produit.slug" :nom="produit.nom" class="bouton-favori" />
        <div v-if="produit.images.length > 1 || (produit.images.length && porte)" class="vignettes">
          <button
            v-for="(image, i) in produit.images" :key="image.url" type="button" :class="{ actif: i === photo }"
            :aria-label="`Photo ${i + 1} : ${image.texte_alternatif}`" @click="photo = i"
          >
            <img :src="adresse(image.url)" alt="" width="48" height="60" loading="lazy">
          </button>
          <button v-if="porte" type="button" class="vignette-mannequin" :class="{ actif: surMannequin }" @click="photo = SUR_MANNEQUIN">Porté</button>
        </div>
      </div>

      <VisionneusePhotos v-model:ouverte="visionneuse" v-model:indice="photo" :photos="produit.images" />

      <div class="infos">
        <p v-if="produit.collection" class="collection">Collection {{ produit.collection }}</p>
        <h1>{{ produit.nom }}</h1>
        <a v-if="produit.nombre_avis && produit.note_moyenne" href="#avis" class="note-resume">
          <NoteEtoiles :note="produit.note_moyenne" />
          {{ formaterNote(produit.note_moyenne) }} ({{ produit.nombre_avis }} avis)
        </a>
        <p class="resume">{{ produit.resume }}</p>
        <!-- Ni prix ni choix : le nom et l'adresse de l'article seulement. Un article d'essai ne se partage pas. -->
        <ChartePartager v-if="!produit.est_essai" :titre="produit.nom" detail="Chez Bibou, par Yasal Santé" :photo="produit.images[0] ? adresse(produit.images[0].url) : null" class="bouton-discret" />

        <template v-if="produit.vendable_en_ligne">
          <p class="prix">
            <ChartePrix :montant="prix" :sur-demande="produit.prix_sur_demande ? PRIX_A_DONNER : undefined" />
            <s v-if="produit.prix_avant_promo" class="barre">{{ formaterFcfa(produit.prix_avant_promo) }}</s>
          </p>
          <p v-if="produit.prix_sur_demande" class="aide">
            Vous créez votre modèle, nous vous envoyons le prix, et rien n'est fabriqué avant votre accord.
          </p>
          <div v-if="outil && ouvreOutil" class="personnaliser">
            <a :href="outil" class="bouton bouton-large">Personnaliser</a>
            <p class="aide">Voyez votre nom et votre logo dessus, puis mettez votre création au panier.</p>
          </div>
          <p v-if="finPromo" class="fin-promo">{{ finPromo }}</p>
          <p v-if="produit.prix_pro" class="aide">
            Prix professionnel : {{ formaterFcfa(produit.prix_pro) }}, pour les soignants et les structures vérifiés.
          </p>

          <div v-if="paliers.length" class="paliers">
            <p class="paliers-titre">Prix dégressifs, selon la quantité de cet article dans la commande</p>
            <table>
              <thead><tr><th scope="col">Quantité</th><th scope="col">Prix la pièce</th><th scope="col">Remise</th></tr></thead>
              <tbody>
                <tr v-for="p in paliers" :key="p.a_partir_de">
                  <td>À partir de {{ p.a_partir_de }}</td>
                  <td>{{ p.prix === null ? '–' : formaterFcfa(p.prix) }}</td>
                  <td>−{{ p.remise_pourcent }} %</td>
                </tr>
              </tbody>
            </table>
          </div>

          <fieldset v-if="formats.length" class="choix">
            <legend>Format</legend>
            <div class="formats">
              <label v-for="f in formats" :key="f.id" class="format" :class="{ actif: format === f.id }">
                <input v-model="format" type="radio" name="format" :value="f.id" class="visuellement-cache">
                <span>{{ f.libelle }}</span>
                <small v-if="f.prix !== null">{{ formaterFcfa(f.prix) }}</small>
              </label>
            </div>
          </fieldset>

          <fieldset v-if="produit.couleurs.length > 1 || (produit.couleurs.length && produit.tailles.length === 0)" class="choix">
            <legend>Couleur : <strong>{{ couleur }}</strong></legend>
            <div class="couleurs">
              <label v-for="c in produit.couleurs" :key="c.nom" class="couleur" :class="{ actif: couleur === c.nom }" :title="c.nom">
                <input v-model="couleur" type="radio" name="couleur" :value="c.nom" class="visuellement-cache">
                <span class="teinte" :style="{ background: c.hex ?? '#ccc' }" />
                <span class="visuellement-cache">{{ c.nom }}</span>
              </label>
            </div>
          </fieldset>

          <fieldset v-if="produit.tailles.length" ref="choixTaille" class="choix">
            <legend>
              {{ produit.rayon_slug === 'chaussures' ? 'Pointure' : 'Taille' }}
              <NuxtLink to="/guide-des-tailles" class="guide">Guide des tailles</NuxtLink>
            </legend>
            <div class="tailles">
              <label v-for="t in produit.tailles" :key="t" class="taille" :class="{ actif: taille === t, indisponible: !tailleDisponible(t), epuisee: tailleDisponible(t) && epuiseTaille(t) }" :title="tailleDisponible(t) && epuiseTaille(t) ? 'Épuisée pour le moment : commandable avec un délai' : undefined">
                <input v-model="taille" type="radio" name="taille" :value="t" :disabled="!tailleDisponible(t)" class="visuellement-cache">
                {{ t }}
              </label>
            </div>
            <p v-if="habituelle && taille === habituelle" class="aide habituelle">Votre taille habituelle dans ce rayon, choisie d'office.</p>
          </fieldset>
          <TrouverTaille
            v-if="produit.tailles.length" :pointure="produit.rayon_slug === 'chaussures'"
            :disponibles="produit.tailles.filter(tailleDisponible)" @choisir="(t: string) => (taille = t)"
          />

          <TexteABroder v-if="produit.personnalisable" v-model:texte="personnalisation" v-model:fil="fil" v-model:ecriture="ecriture" prefixe="texte" :tissu="teinte" :grave="grave">
            <p v-if="nomRepris && personnalisation === nomBrode" class="aide">Repris de l'accueil. Effacez-le si vous ne voulez pas de {{ grave ? 'gravure' : 'broderie' }}.</p>
            <p class="aide">Nous vérifions l'orthographe avec vous avant de {{ grave ? 'graver' : 'broder' }}. <NuxtLink to="/broderie">En savoir plus</NuxtLink></p>
          </TexteABroder>
          <LienOutil
            v-if="!outil && produit.personnalisable && RAYONS_MOCKUPS.includes(produit.rayon_slug)" :vers="OUTIL_MOCKUPS"
            titre="Essayer avec mon nom" texte="Votre nom, votre fonction et votre logo sur nos modèles, en photo."
          />
          <ChoixLogo v-if="produit.personnalisable" v-model="logo" :dessin="dessinVisible" />

          <div v-if="produit.en_tete && enTetesGardes.length" class="en-tetes-gardes">
            <p class="etiquette">Vos en-têtes déjà commandés</p>
            <div class="choix-en-tetes">
              <button
                v-for="(g, i) in enTetesGardes" :key="i" type="button" class="bouton bouton-secondaire"
                :aria-pressed="enTeteRepris(g)" @click="reprendreEnTete(g)"
              >
                {{ g.en_tete.structure }}<template v-if="produit.en_tete === 'prescripteur' && g.en_tete.prescripteur">, {{ g.en_tete.prescripteur }}</template>
              </button>
            </div>
          </div>
          <SaisieEnTete v-if="produit.en_tete" v-model="enTete" :type="produit.en_tete" />
          <div v-if="plage" class="champ">
            <label for="premier-numero">Premier numéro</label>
            <input id="premier-numero" v-model.number="premierNumero" type="number" min="1" max="9999999" placeholder="1" inputmode="numeric">
            <span class="aide">{{ produit.feuillets_numerotes }} numéros par carnet : vos feuilles seront numérotées du {{ plage[0].toLocaleString('fr-FR') }} au {{ plage[1].toLocaleString('fr-FR') }}. Pour continuer une série, indiquez le numéro qui suit le dernier utilisé.</span>
          </div>

          <p v-if="phraseStock" class="stock" :class="etatStock?.disponibilite" role="status">
            {{ phraseStock }}
            <a v-if="lienRetourEnStock" :href="lienRetourEnStock" target="_blank" rel="noopener" class="prevenir">
              Prévenez-moi sur WhatsApp quand il revient
            </a>
          </p>

          <div class="achat">
            <div class="champ quantite">
              <label for="quantite">Quantité</label>
              <input id="quantite" v-model.number="quantite" type="number" inputmode="numeric" min="1" max="500">
            </div>
            <button type="button" class="bouton" :class="{ 'bouton-secondaire': produit.prix_sur_demande && outil && ouvreOutil }" @click="ajouterAuPanier">{{ produit.prix_sur_demande ? 'Demander le prix' : 'Ajouter au panier' }}</button>
          </div>
          <p v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</p>
          <p v-if="ajoute" class="alerte alerte-succes" role="status">
            Ajouté au panier. <NuxtLink to="/panier">Voir le panier</NuxtLink>
          </p>
          <p v-if="acompte" class="acompte">
            {{ acompte }} <NuxtLink to="/conditions#acompte">Conditions</NuxtLink>
          </p>
          <div class="liens-plus">
            <NuxtLink v-if="composer" :to="composer">Composer une tenue avec cet article</NuxtLink>
            <NuxtLink v-if="produit.personnalisable" :to="{ path: '/commande-equipe', query: { produit: produit.slug, couleur: couleur ?? undefined } }">
              Commander pour une équipe (un nom par personne)
            </NuxtLink>
          </div>
          <ul class="garanties">
            <li>{{ delai }}</li>
            <li>{{ produit.acompte_pourcent && produit.acompte_toujours ? `Acompte de ${produit.acompte_pourcent} % à la confirmation, le reste à la livraison` : 'Paiement à la livraison' }}, en espèces ou par transfert Orange Money ou Moov Money.</li>
            <li>Pour une équipe : <NuxtLink to="/services#structures">demandez un devis</NuxtLink> au prix professionnel.</li>
            <li>Livraison, échanges, broderie : <NuxtLink to="/questions-frequentes">questions fréquentes</NuxtLink>.</li>
          </ul>
        </template>

        <div v-else class="alerte alerte-info">
          Cet article relève du domaine pharmaceutique : il est délivré par notre pharmacien
          partenaire. Demandez-le par WhatsApp, nous vous mettons en relation.
        </div>

        <a :href="lienWhatsapp" target="_blank" rel="noopener" :class="produit.vendable_en_ligne ? 'bouton bouton-discret' : 'bouton bouton-large'">
          {{ produit.vendable_en_ligne ? 'Une question ? Écrivez-nous sur WhatsApp' : 'Demander sur WhatsApp' }}
        </a>

        <div class="details">
          <details v-if="produit.description" open>
            <summary>Description</summary>
            <p>{{ produit.description }}</p>
          </details>
          <details v-if="produit.matiere || produit.entretien">
            <summary>Matière et entretien</summary>
            <p v-if="produit.matiere">{{ produit.matiere }}</p>
            <p v-if="produit.entretien">{{ produit.entretien }}</p>
          </details>
          <details v-if="metiersDuProduit.length">
            <summary>Pour quels métiers</summary>
            <p class="metiers">
              <NuxtLink v-for="m in metiersDuProduit" :key="m.slug" :to="`/metiers/${m.slug}`" class="pastille">{{ m.nom }}</NuxtLink>
            </p>
          </details>
        </div>
      </div>
    </div>

    <section v-if="produit.vendable_en_ligne && complements?.length" class="ensemble" aria-labelledby="titre-ensemble">
      <h2 id="titre-ensemble">Souvent pris ensemble</h2>
      <p class="aide">Pour compléter la tenue : choisissez la taille et ajoutez, sans quitter cette page.</p>
      <div class="liste-ensemble">
        <AjoutRapide v-for="p in complements" :key="p.id" :produit="p" :whatsapp="numeroWhatsapp" />
      </div>
    </section>

    <AvisProduit v-if="produit.vendable_en_ligne && avis" :slug="produit.slug" :page="avis" />

    <section v-if="suggestions.length" class="suggestions">
      <h2>Dans le même rayon</h2>
      <GrilleProduits :produits="suggestions" />
    </section>

    <VusRecemment :exclure="produit.slug" />

    <template v-if="produit.vendable_en_ligne && prix !== null">
      <div class="espace-barre" />
      <div class="barre-achat" aria-label="Achat rapide" role="region">
        <span class="barre-prix">
          <strong>{{ formaterFcfa(prix) }}</strong>
          <small :class="{ manque: erreur }">{{ erreur || resumeChoix || 'Choisissez votre taille' }}</small>
        </span>
        <NuxtLink v-if="ajoute" to="/panier" class="bouton bouton-sourire">Voir le panier</NuxtLink>
        <button v-else type="button" class="bouton" @click="ajouterDepuisLaBarre">Ajouter</button>
      </div>
    </template>
  </section>
</template>

<style scoped>
.personnaliser { margin: 12px 0; }
.personnaliser .aide { margin: 6px 0 0; }
.prix :deep(.prix) { white-space: normal; }
.habituelle { margin: 6px 0 0; }
.stock { margin: 4px 0 10px; font-weight: 650; color: var(--succes); display: grid; gap: 4px; }
.stock.peu { color: #a15c00; }
.stock.epuise { color: var(--texte); font-weight: 600; }
.stock .prevenir { font-weight: 650; justify-self: start; }
.taille.epuisee { border-style: dashed; color: var(--texte-doux); }
.ensemble { margin-top: 40px; max-width: 720px; }
.ensemble h2 { margin-bottom: 4px; }
.liste-ensemble { margin-top: 8px; border-bottom: 1px solid var(--bordure); }
.fiche { padding-top: 20px; }
.fil { margin-bottom: 16px; color: var(--texte-doux); font-size: 0.92rem; }
.fil a { color: inherit; }
.colonnes { display: grid; gap: 28px; grid-template-columns: 1fr; }
@media (min-width: 860px) { .colonnes { grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); align-items: start; } }
.visuel { position: relative; display: grid; place-items: center; aspect-ratio: 4 / 5; border-radius: var(--rayon); background: var(--fond-doux); overflow: hidden; }
@media (min-width: 860px) { .visuel { position: sticky; top: 140px; } }
.visuel img { width: 100%; height: 100%; object-fit: cover; }
.visuel .agrandir { position: relative; width: 100%; height: 100%; padding: 0; border: 0; background: none; cursor: zoom-in; }
.visuel .loupe {
  position: absolute; right: 10px; bottom: 10px; display: grid; place-items: center; width: 36px; height: 36px;
  border-radius: 50%; background: rgb(255 255 255 / 0.92); color: var(--texte);
}
.visuel .loupe svg { fill: none; stroke: currentColor; stroke-width: 2; stroke-linecap: round; }
.badges { position: absolute; top: 14px; left: 14px; display: flex; gap: 6px; }
.bouton-favori { position: absolute; top: 12px; right: 12px; }
.vignettes { position: absolute; bottom: 12px; left: 12px; display: flex; gap: 6px; }
.vignettes button { padding: 0; border: 2px solid transparent; border-radius: 8px; overflow: hidden; background: #fff; cursor: pointer; }
.vignettes button.actif { border-color: var(--primaire); }
.vignettes img { width: 48px; height: 60px; object-fit: cover; }
.badge { padding: 4px 10px; border-radius: 999px; background: var(--primaire); color: #fff; font-size: 0.82rem; font-weight: 750; }
.badge-promo { background: var(--accent); color: var(--texte); }
.badge-essai { background: #5b2a86; color: #fff; }
.collection { margin: 0; color: var(--primaire); font-weight: 700; font-size: 0.92rem; }
.infos h1 { margin: 4px 0 8px; }
.note-resume { display: inline-flex; align-items: center; gap: 8px; color: var(--texte); font-weight: 600; text-decoration: none; margin-bottom: 6px; }
.note-resume:hover { text-decoration: underline; }
.resume { color: var(--texte-doux); font-size: 1.05rem; }
.prix { font-size: 1.6rem; margin: 0 0 4px; display: flex; align-items: baseline; gap: 12px; font-weight: 800; }
/* Plus précis que la règle propre au composant enfant : ne dépend pas de l'ordre des styles. */
.prix .prix { font-weight: inherit; }
.barre { color: var(--texte-doux); font-size: 1.05rem; font-weight: 400; }
.fin-promo { display: inline-block; margin: 0 0 8px; padding: 3px 10px; border-radius: 999px; background: var(--accent-clair); color: var(--accent-texte); font-weight: 700; font-size: 0.92rem; }
.choix { border: 0; padding: 0; margin: 18px 0; }
.choix legend { font-weight: 650; margin-bottom: 8px; display: flex; gap: 12px; align-items: baseline; }
.guide { font-weight: 500; font-size: 0.9rem; }
.couleurs, .tailles { display: flex; flex-wrap: wrap; gap: 8px; }
.couleur { width: 44px; height: 44px; border-radius: 50%; display: grid; place-items: center; cursor: pointer; box-shadow: inset 0 0 0 1.5px var(--bordure); }
.couleur.actif { box-shadow: inset 0 0 0 2.5px var(--primaire); }
.teinte { width: 28px; height: 28px; border-radius: 50%; box-shadow: inset 0 0 0 1px rgba(23, 21, 58, 0.25); }
.taille {
  min-width: 52px; min-height: 44px; padding: 0 12px; display: inline-grid; place-items: center; font-weight: 650;
  border: 1.5px solid var(--bordure); border-radius: 10px; background: var(--surface); cursor: pointer;
}
.taille.actif { border-color: var(--primaire); background: var(--primaire-clair); color: var(--primaire-fonce); }
.taille.indisponible { opacity: 0.4; text-decoration: line-through; cursor: not-allowed; }
.couleur:focus-within, .taille:focus-within, .format:focus-within { outline: 3px solid var(--accent); outline-offset: 2px; }
.formats { display: grid; gap: 8px; }
.format {
  min-height: 48px; padding: 8px 14px; display: flex; justify-content: space-between; align-items: center; gap: 12px;
  font-weight: 650; border: 1.5px solid var(--bordure); border-radius: 10px; background: var(--surface); cursor: pointer;
}
.format small { color: var(--texte-doux); font-weight: 500; white-space: nowrap; }
.format.actif { border-color: var(--primaire); background: var(--primaire-clair); color: var(--primaire-fonce); }
.paliers { margin: 12px 0 4px; }
.paliers-titre { margin: 0 0 6px; font-weight: 650; font-size: 0.95rem; }
.paliers table { width: 100%; border-collapse: collapse; font-size: 0.95rem; }
.paliers th, .paliers td { padding: 6px 8px; text-align: left; border-bottom: 1px solid var(--bordure); }
.paliers th { font-size: 0.85rem; color: var(--texte-doux); font-weight: 600; }
.achat { display: flex; align-items: flex-end; gap: 12px; margin: 16px 0 12px; }
.achat .champ { margin: 0; }
.quantite input { width: 92px; }
.achat .bouton { flex: 1; }
.liens-plus { display: grid; justify-items: start; gap: 6px; margin-top: 12px; font-weight: 650; }
.acompte { margin: 12px 0 0; padding: 10px 12px; border-radius: 10px; background: var(--accent-clair); color: var(--accent-texte); font-size: 0.95rem; }
.acompte a { color: inherit; font-weight: 650; }
.garanties { margin: 12px 0; padding-left: 1.1em; display: grid; gap: 6px; color: var(--texte-doux); font-size: 0.95rem; }
.details { margin-top: 18px; border-top: 1px solid var(--bordure); }
.details details { border-bottom: 1px solid var(--bordure); padding: 4px 0; }
.details summary { padding: 12px 0; font-weight: 750; cursor: pointer; }
.details p { margin: 0 0 12px; }
.metiers { display: flex; flex-wrap: wrap; gap: 6px; }
.metiers a { text-decoration: none; }
.suggestions { margin-top: 40px; }
/* Logo du client sur un article dessiné sans mannequin (repère : le dessin fait 100 × 125). */
.visuel .apercu-logo { position: absolute; height: auto; object-fit: contain; pointer-events: none; }
.visuel .logo-poitrine { left: 56%; top: 34%; width: 9%; }
.visuel .logo-manche { left: 77%; top: 27%; width: 6%; transform: rotate(-20deg); }
.visuel .logo-dos { left: 38%; top: 34%; width: 24%; }
.visuel .genre { position: absolute; bottom: 12px; right: 12px; }
.recadrer {
  position: absolute; bottom: 64px; right: 12px; min-height: 36px; padding: 0 14px; border: 0; border-radius: 999px;
  background: var(--surface); color: var(--texte); font: inherit; font-size: 0.85rem; font-weight: 650; cursor: pointer;
  box-shadow: 0 1px 6px rgba(23, 21, 58, 0.16);
}
.vignettes .vignette-mannequin { width: 52px; height: 64px; font: inherit; font-size: 0.78rem; font-weight: 700; color: var(--texte); }
.espace-barre, .barre-achat { display: none; }
@media (max-width: 900px) {
  .espace-barre { display: block; height: calc(76px + env(safe-area-inset-bottom)); }
  .barre-achat {
    position: fixed; left: 0; right: 0; bottom: 0; z-index: 25; display: flex; align-items: center; gap: 12px;
    padding: 10px 16px calc(10px + env(safe-area-inset-bottom)); background: var(--surface);
    border-top: 1px solid var(--bordure); box-shadow: 0 -6px 20px rgba(23, 21, 58, 0.08);
  }
  .barre-prix { display: grid; line-height: 1.25; min-width: 0; }
  .barre-prix strong { font-size: 1.1rem; }
  .barre-prix small { color: var(--texte-doux); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .barre-prix .manque { color: var(--danger); font-weight: 650; }
  .barre-achat .bouton { flex: 1; min-height: 50px; font-size: 1.05rem; }
}
@media print { .barre-achat, .espace-barre { display: none !important; } }
.en-tetes-gardes { display: grid; gap: 6px; margin-top: 12px; }
.en-tetes-gardes .etiquette { margin: 0; font-weight: 650; }
.choix-en-tetes { display: flex; flex-wrap: wrap; gap: 8px; }
.choix-en-tetes .bouton { min-height: 40px; font-size: 0.95rem; }
.choix-en-tetes .bouton[aria-pressed='true'] { background: var(--primaire-clair); border-color: var(--primaire); }
</style>
