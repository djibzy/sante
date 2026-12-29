<script setup lang="ts">
import type { ProduitDetail, Variante } from '~/types/catalogue'
import type { CouleurFil, Ecriture } from '~/utils/broderie'
import type { CreationAReprendre } from '~/utils/outils'

// Retour des outils de création : la page relit le dessin gardé dans ce navigateur, trouve
// l'article qui lui correspond et le montre au client avant de le mettre au panier. Sans article
// ou sans prix, rien n'est deviné : la création se demande en devis, ou à l'équipe.
useSeoMeta({ title: 'Votre création', robots: 'noindex' })
interface Reprise {
  source: CreationAReprendre
  produit: ProduitDetail | null
  motif: string | null
  variante: string // identifiant ; vide : à choisir
  fil: CouleurFil | ''
  ecriture: Ecriture | ''
  ajoutee: boolean
}

const route = useRoute()
const { appeler } = useApiBoutique()
const { requete } = useApercu()
const { attendre } = useSession()
const { ajouter } = usePanier()
const { numero: whatsapp } = await useWhatsapp()
const outil = computed(() => (route.query.outil === 'mockups' ? 'mockups' : 'papeterie'))
const retour = computed(() => (outil.value === 'mockups' ? OUTIL_MOCKUPS : OUTIL_PAPETERIE))
const reprises = ref<Reprise[]>([])
const etat = ref<'lecture' | 'prete' | 'vide' | 'panne'>('lecture')
const erreur = ref('')
const envoi = ref(false)

/** La variante dessinée si elle existe, la seule possible, sinon aucune : au client de choisir. */
function varianteDe(produit: ProduitDetail, source: CreationAReprendre): string {
  if (produit.variantes.length === 1) return produit.variantes[0]!.id
  const tailles: Record<string, string> = { '3XL': 'XXXL', XXXL: '3XL' }
  return produit.variantes.find((v: Variante) =>
    (!v.couleur_hex || v.couleur_hex === source.couleur_hex)
    && (!v.taille || v.taille === source.taille || v.taille === tailles[source.taille ?? ''])
    && (v.couleur_hex || v.taille))?.id ?? ''
}

async function lire() {
  etat.value = 'lecture'
  let sources: CreationAReprendre[] = []
  try {
    if (outil.value === 'mockups') {
      const tenue = creationMockups()
      sources = tenue ? [tenue] : []
    } else {
      sources = creationsPapeterie(String(route.query.ref ?? ''))
    }
  } catch {
    sources = [] // mémoire bloquée ou illisible
  }
  if (!sources.length) {
    etat.value = 'vide'
    return
  }
  try {
    await attendre() // en aperçu, l'API doit reconnaître le propriétaire
    reprises.value = await Promise.all(sources.map(async (source) => {
      const { produit, motif } = await appeler<{ produit: ProduitDetail | null, motif: string | null }>(
        '/api/v1/creations/article', { query: { modele: source.creation.modele, ...requete.value } },
      )
      return {
        source, produit, motif, ajoutee: false,
        variante: produit ? varianteDe(produit, source) : '',
        fil: source.fil ?? '', ecriture: source.ecriture ?? '',
      } satisfies Reprise
    }))
    etat.value = 'prete'
  } catch (e) {
    erreur.value = messageErreur(e)
    etat.value = 'panne'
  }
}
onMounted(lire)

/** Ce qui empêche de mettre cette création au panier, ou null. */
function obstacle(r: Reprise): string | null {
  const { source, produit } = r
  if (!produit) return r.motif
  if (source.trop_long) return `La broderie tient ${SIGNES_PAR_LIGNE} signes par ligne. Revenez à l'outil pour raccourcir le nom ou la fonction.`
  if (source.quantite > 500) return 'Au-delà de 500, écrivez-nous : nous préparons votre commande avec vous.'
  if (produit.en_tete && (source.en_tete?.structure.length ?? 0) < 2) return 'Revenez à l\'outil pour écrire le nom de votre structure.'
  if (produit.en_tete === 'prescripteur' && !(source.en_tete?.prescripteur && source.en_tete.numero_ordre)) {
    return 'Revenez à l\'outil pour écrire le prescripteur et son numéro d\'inscription à l\'Ordre.'
  }
  if (produit.variantes.length && !r.variante) return produit.tailles.length || produit.couleurs.length ? 'Choisissez la taille et la couleur ci-dessus.' : 'Choisissez le format ci-dessus.'
  return null
}
const enDevis = (r: Reprise) => !!r.produit && (r.produit.prix_sur_demande || !!r.source.sur_devis)
const pretes = computed(() => reprises.value.filter(r => r.produit && !r.ajoutee && !obstacle(r)))
const prixDe = (r: Reprise) => {
  if (enDevis(r)) return null
  return r.produit?.variantes.find(v => v.id === r.variante)?.prix ?? r.produit?.prix_public ?? null
}

/** Le logo redessiné : 1600 points au plus, en PNG, et sa petite image pour le panier. */
async function preparerLogo(src: string): Promise<{ fichier: Blob, vignette: string }> {
  const image = new Image()
  await new Promise((ok, non) => {
    image.onload = ok
    image.onerror = non
    image.src = src
  })
  const dessiner = (max: number) => {
    const [l, h] = [image.naturalWidth || 800, image.naturalHeight || 800]
    const echelle = Math.min(1, max / Math.max(l, h))
    const toile = document.createElement('canvas')
    toile.width = Math.max(1, Math.round(l * echelle))
    toile.height = Math.max(1, Math.round(h * echelle))
    toile.getContext('2d')!.drawImage(image, 0, 0, toile.width, toile.height)
    return toile
  }
  const fichier = await new Promise<Blob>((ok, non) =>
    dessiner(1600).toBlob(b => (b ? ok(b) : non(new Error('logo illisible'))), 'image/png'))
  return { fichier, vignette: dessiner(96).toDataURL('image/png') }
}

async function mettreAuPanier() {
  if (envoi.value || !pretes.value.length) return
  envoi.value = true
  erreur.value = ''
  const envoyes = new Map<string, { jeton: string, vignette: string }>() // un même logo part une fois
  try {
    for (const r of pretes.value) {
      const { source, produit } = r
      const p = produit!
      let logo = source.logo_src ? envoyes.get(source.logo_src) : undefined
      if (source.logo_src && p.personnalisable !== false && !logo) {
        const { fichier, vignette } = await preparerLogo(source.logo_src)
        const corps = new FormData()
        corps.append('fichier', fichier, 'logo.png')
        const recu = await appeler<{ logo: string }>('/api/v1/logos', { method: 'POST', body: corps })
        logo = { jeton: recu.logo, vignette }
        envoyes.set(source.logo_src, logo)
      }
      const variante = p.variantes.find(v => v.id === r.variante) ?? null
      ajouter({
        produit_id: p.id,
        variante_id: variante?.id ?? null,
        quantite: source.quantite,
        personnalisation: p.personnalisable ? source.personnalisation : null,
        fil: r.fil || null,
        ecriture: r.ecriture || null,
        couleur: variante?.couleur ?? null,
        couleur_hex: variante?.couleur_hex ?? source.couleur_hex,
        logo: logo?.jeton ?? null,
        emplacement_logo: logo ? source.emplacement_logo ?? 'poitrine' : null,
        logo_vignette: logo?.vignette ?? null,
        en_tete: p.en_tete ? source.en_tete : null,
        numero_debut: p.feuillets_numerotes ? source.numero_debut : null,
        creation: source.creation,
        sur_devis: !!source.sur_devis,
        slug: p.slug,
        nom: p.nom,
        variante: variante?.libelle ?? null,
        rayon_slug: p.rayon_slug,
        prix_indicatif: prixDe(r),
      })
      r.ajoutee = true
    }
    if (outil.value === 'mockups') localStorage.removeItem(CLE_TENUE)
    if (reprises.value.every(r => r.ajoutee)) await navigateTo('/panier', { replace: true })
  } catch (e) {
    erreur.value = e instanceof Event || (e instanceof Error && e.message === 'logo illisible')
      ? 'Votre logo ne se lit pas. Revenez à l\'outil et choisissez une photo ou un PNG.'
      : messageErreur(e)
  } finally {
    envoi.value = false
  }
}

const lienWhatsapp = (r: Reprise) => `https://wa.me/${whatsapp.value}?text=${encodeURIComponent(
  [`Bonjour, j'ai créé ceci sur votre site (quantité : ${r.source.quantite}) :`, ...r.source.creation.resume].join('\n').slice(0, 1500))}`
</script>

<template>
  <section class="conteneur reprise-outil">
    <a :href="retour" class="retour">Revenir à l'outil</a>
    <h1>Votre création</h1>
    <p v-if="etat === 'lecture'" class="aide" role="status">Nous retrouvons votre création…</p>
    <div v-else-if="etat === 'vide'" class="carte bloc">
      <p>Aucune création à reprendre sur cet appareil. Elle se garde dans le navigateur où vous l'avez faite, sauf en navigation privée.</p>
      <a :href="retour" class="bouton">Ouvrir l'outil</a>
    </div>
    <div v-else-if="etat === 'panne'" class="carte bloc">
      <p class="alerte alerte-erreur" role="alert">{{ erreur }}</p>
      <p>Votre création est gardée sur cet appareil.</p>
      <button type="button" class="bouton" @click="lire">Réessayer</button>
    </div>
    <template v-else>
      <p>Vérifiez l'orthographe et les choix : c'est ce que nous fabriquerons.</p>
      <ul class="creations">
        <li v-for="(r, i) in reprises" :key="i" class="carte bloc">
          <h2>{{ r.produit?.nom ?? r.source.nom }}</h2>
          <p v-if="r.ajoutee" class="alerte alerte-succes" role="status">Mis au panier.</p>
          <ul class="details">
            <li>Quantité : {{ r.source.quantite }}</li>
            <li v-for="(ligne, j) in r.source.creation.resume" :key="j">{{ ligne }}</li>
          </ul>
          <template v-if="r.produit && !r.ajoutee">
            <div v-if="r.produit.variantes.length > 1" class="champ">
              <label :for="`variante-${i}`">{{ r.produit.tailles.length || r.produit.couleurs.length ? 'Taille et couleur' : 'Format' }}</label>
              <select :id="`variante-${i}`" v-model="r.variante">
                <option value="" disabled>Choisir</option>
                <option v-for="v in r.produit.variantes" :key="v.id" :value="v.id">{{ v.libelle }}</option>
              </select>
              <span v-if="!varianteDe(r.produit, r.source) && r.source.couleur_hex" class="aide">Votre dessin n'a pas d'équivalent exact : choisissez ce qui s'en approche le plus.</span>
            </div>
            <div v-if="r.source.brode && r.source.personnalisation" class="finitions">
              <div class="champ">
                <label :for="`fil-${i}`">Couleur du fil</label>
                <select :id="`fil-${i}`" v-model="r.fil">
                  <option value="">L'atelier choisit</option>
                  <option v-for="f in FILS" :key="f.code" :value="f.code">{{ f.nom }}</option>
                </select>
              </div>
              <div class="champ">
                <label :for="`ecriture-${i}`">Écriture</label>
                <select :id="`ecriture-${i}`" v-model="r.ecriture">
                  <option value="">L'atelier choisit</option>
                  <option v-for="e in ECRITURES" :key="e.code" :value="e.code">{{ e.nom }}</option>
                </select>
              </div>
              <p class="aide">Notre atelier a 8 fils et 3 écritures : voici les plus proches de votre dessin.</p>
            </div>
          </template>
          <p v-if="r.source.logo_exemple" class="alerte alerte-info">
            Le logo de votre dessin est notre exemple. Revenez à l'outil pour mettre le vôtre, ou retirez-le.
          </p>
          <p v-if="r.source.image_perdue" class="alerte alerte-info">
            Une image de votre dessin ne nous parvient pas d'ici : envoyez-la-nous par WhatsApp après votre demande.
          </p>
          <p class="prix-creation">
            <strong v-if="!r.produit">{{ r.motif }}</strong>
            <strong v-else-if="prixDe(r) === null">{{ PRIX_A_DONNER }}</strong>
            <template v-else><strong>{{ formaterFcfa(prixDe(r)!) }}</strong> la pièce, sans le logo ni les remises : le panier fait le compte.</template>
          </p>
          <p v-if="r.produit && r.source.sur_devis" class="aide">{{ r.source.sur_devis }} Nous vous en donnons le prix avant de commencer.</p>
          <p v-if="r.produit && !r.ajoutee && obstacle(r)" class="alerte alerte-erreur">{{ obstacle(r) }}</p>
          <a v-if="!r.produit && whatsapp" :href="lienWhatsapp(r)" target="_blank" rel="noopener" class="bouton bouton-secondaire">Nous l'envoyer sur WhatsApp</a>
          <NuxtLink v-else-if="!r.produit" to="/contact" class="bouton bouton-secondaire">Nous écrire</NuxtLink>
        </li>
      </ul>
      <p v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</p>
      <div class="suite">
        <button v-if="reprises.some(r => r.produit && !r.ajoutee)" type="button" class="bouton" :disabled="envoi || !pretes.length" @click="mettreAuPanier">
          {{ envoi ? 'Envoi de votre logo…' : 'Mettre au panier' }}
        </button>
        <NuxtLink v-if="reprises.some(r => r.ajoutee)" to="/panier" class="bouton">Voir le panier</NuxtLink>
        <a :href="retour" class="bouton bouton-secondaire">Modifier</a>
      </div>
    </template>
  </section>
</template>

<style scoped>
.reprise-outil { padding-top: 20px; max-width: 760px; }
.retour { display: inline-block; margin-bottom: 12px; font-size: 0.95rem; }
.bloc { padding: 18px; display: grid; gap: 12px; justify-items: start; }
.bloc h2, .bloc p { margin: 0; }
.creations { list-style: none; margin: 16px 0; padding: 0; display: grid; gap: 14px; }
.details { margin: 0; padding-left: 1.1em; overflow-wrap: anywhere; }
.bloc .champ { width: 100%; margin: 0; }
.finitions { width: 100%; display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: 10px; }
.finitions .aide { grid-column: 1 / -1; }
.suite { display: flex; flex-wrap: wrap; gap: 10px; }
</style>
