<script setup lang="ts">
import type { CouleurFil, Ecriture } from '~/utils/broderie'
import type { Couleur, PageProduits, ProduitDetail, ProduitResume } from '~/types/catalogue'
import type { TenueGestion, TenueProposee } from '~/types/tenues'
import type { PieceHabillee } from '~/utils/formes'
import type { PhotoDeVetement } from '~/utils/photos'
import type { ClePiece, Rubrique } from '~/utils/rubriques'

// Cabine d'essayage : chaque pièce et sa couleur habillent le mannequin, puis toute la tenue
// part au panier. La tenue est dans l'adresse : elle se partage par WhatsApp.
useSeoMeta({
  title: 'Composer ma tenue',
  description: 'Essayez les couleurs : tunique, pantalon, blouse, chaussures et calot sur un mannequin, puis ajoutez toute la tenue au panier.',
})

type Cle = ClePiece
const BLANC = '#f1f0f6' // article sans couleur indiquée

const route = useRoute()
const router = useRouter()
const { appeler } = useApiBoutique()
const { requete: apercu } = useApercu()
const { ajouter } = usePanier()
// Toutes les tenues tiennent dans une page (une soixantaine d'articles au plus pour l'instant).
const { data: page } = await useBoutiqueFetch<PageProduits>('/api/v1/produits', { query: { univers: 'tenues', par_page: 60 } })
const produits = computed(() => (page.value?.elements ?? []).filter(p => p.vendable_en_ligne))
const { data: idees } = await useBoutiqueFetch<TenueProposee[]>('/api/v1/tenues-proposees')
function partirDe(idee: TenueProposee) {
  ajoute.value = false
  for (const cle of Object.keys(mesPhotos) as Cle[]) delete mesPhotos[cle]
  for (const cle of Object.keys(tailles) as Cle[]) tailles[cle] = ''
  void router.replace({ query: habiller(idee.pieces).requete })
}
// « Ma photo » : le client photographie son vêtement, il habille le mannequin. Tout se fait sur
// l'appareil ; la photo ne part que s'il demande la pièce et coche l'envoi.
const mesPhotos = reactive<Partial<Record<Cle, PhotoDeVetement & { forme: string, fichier: Blob }>>>({})
const lecture = ref<Cle | null>(null)
const erreurPhoto = reactive<Partial<Record<Cle, string>>>({})
async function prendrePhoto(r: Rubrique, evenement: Event) {
  const champ = evenement.target as HTMLInputElement
  const fichier = champ.files?.[0]
  champ.value = '' // la même photo peut être reprise
  if (!fichier) return
  delete erreurPhoto[r.cle]
  lecture.value = r.cle
  try {
    const actuelle = choisis.value[r.cle]?.produit
    const vetement = await preparerVetement(fichier)
    mesPhotos[r.cle] = { ...vetement, fichier, forme: mesPhotos[r.cle]?.forme ?? (actuelle ? forme(actuelle) : null) ?? r.formes[0]! }
    mettreAJour({ [r.cle]: undefined, [`${r.cle}_couleur`]: undefined })
  } catch (e) {
    erreurPhoto[r.cle] = e instanceof Error ? e.message : 'Cette photo ne peut pas être lue.'
  } finally {
    lecture.value = null
  }
}
const proches = computed(() => Object.fromEntries(RUBRIQUES.map((r) => {
  const p = mesPhotos[r.cle]
  return [r.cle, p ? articlesProches(produits.value, [p.forme], p.hex) : []]
})) as Record<Cle, ReturnType<typeof articlesProches>>)
function prendreEnBoutique(cle: Cle, slug: string, couleur: string) {
  tailles[cle] = ''
  delete mesPhotos[cle]
  mettreAJour({ [cle]: slug, [`${cle}_couleur`]: couleur })
}
const photosADemander = computed(() => RUBRIQUES.flatMap(r => (mesPhotos[r.cle] ? [mesPhotos[r.cle]!.fichier] : [])))
const propositionDemande = computed(() => `Je voudrais : ${RUBRIQUES.flatMap(r => (mesPhotos[r.cle] ? [NOMS_FORMES[mesPhotos[r.cle]!.forme]!.toLowerCase()] : [])).join(', ')}, comme sur ma photo.`)
const forme = (p: ProduitResume) => formeArticle(p.rayon_slug, p.slug)
const articles = (r: Rubrique) => produits.value.filter(p => r.formes.includes(forme(p) ?? ''))

// Sans rien dans l'adresse : une tunique et un pantalon blanc pour commencer.
const texte = (v: unknown) => (typeof v === 'string' && v ? v : null)
const vierge = computed(() => !('vide' in route.query) && !RUBRIQUES.some(r => r.cle in route.query))
const uni = (p: ProduitResume) => !p.couleurs[0]?.nom.toLowerCase().startsWith('wax')
function selection(r: Rubrique): { produit: ProduitResume, couleur: Couleur | null } | null {
  const defaut = vierge.value && (r.cle === 'haut' || r.cle === 'bas') ? articles(r).find(uni) ?? articles(r)[0] : undefined
  const produit = articles(r).find(p => p.slug === texte(route.query[r.cle])) ?? defaut
  if (!produit) return null
  const demandee = texte(route.query[`${r.cle}_couleur`]) ?? (vierge.value && r.cle === 'bas' ? 'Blanc' : null)
  const couleur = produit.couleurs.find(c => c.nom === demandee && c.hex) ?? produit.couleurs.find(c => c.hex) ?? null
  return { produit, couleur }
}
const choisis = computed(() => Object.fromEntries(RUBRIQUES.map(r => [r.cle, selection(r)])) as Record<Cle, ReturnType<typeof selection>>)

function requeteActuelle(): Record<string, string> {
  const requete: Record<string, string> = {}
  for (const r of RUBRIQUES) {
    const choisi = choisis.value[r.cle]
    if (!choisi) continue
    requete[r.cle] = choisi.produit.slug
    if (choisi.couleur) requete[`${r.cle}_couleur`] = choisi.couleur.nom
  }
  return requete
}
function mettreAJour(changements: Record<string, string | undefined>) {
  ajoute.value = false
  const requete: Record<string, string | undefined> = { ...requeteActuelle(), ...changements }
  delete requete.vide
  if (!Object.values(requete).some(Boolean)) requete.vide = '1' // tout retiré : rester sans défaut
  void router.replace({ query: requete })
}
function choisirProduit(cle: Cle, slug?: string) {
  tailles[cle] = ''
  delete mesPhotos[cle]
  mettreAJour({ [cle]: slug, [`${cle}_couleur`]: undefined })
}

// Le mannequin, la description pour les lecteurs d'écran, le total.
function piece(cle: Cle): PieceHabillee | null {
  const mienne = mesPhotos[cle]
  if (mienne) return { forme: mienne.forme, hex: mienne.hex, photo: mienne.adresse }
  const choisi = choisis.value[cle]
  const f = choisi ? forme(choisi.produit) : null
  if (!choisi || !f) return null
  return { forme: f, hex: choisi.couleur?.hex ?? BLANC, couleur: choisi.couleur?.nom ?? null, brode: choisi.produit.personnalisable }
}
const habits = computed(() => Object.fromEntries(RUBRIQUES.map(r => [r.cle, piece(r.cle)])))
const resume = computed(() => RUBRIQUES.map(r => choisis.value[r.cle])
  .filter((c): c is NonNullable<typeof c> => !!c)
  .map(c => (c.couleur ? `${c.produit.nom} (${c.couleur.nom})` : c.produit.nom)))
const habille = computed(() => [...resume.value, ...RUBRIQUES.flatMap(r => (mesPhotos[r.cle] ? [`${NOMS_FORMES[mesPhotos[r.cle]!.forme]!.toLowerCase()} de votre photo`] : []))])
const description = computed(() => (habille.value.length ? `Mannequin vêtu de : ${habille.value.join(', ')}` : 'Mannequin sans vêtement choisi'))
const total = computed(() => RUBRIQUES.reduce((somme, r) => somme + (choisis.value[r.cle]?.produit.prix_public ?? 0), 0))

// Couleurs assorties au haut choisi : ton sur ton, ou neutres (blanc, gris, bleu marine).
function accord(cle: Cle, hex: string | null): string | null {
  const repere = choisis.value.haut?.couleur?.hex
  if (cle === 'haut' || !hex || !repere) return null
  if (ecart(hex, repere) < 10) return 'ton sur ton'
  return estNeutre(hex) ? 'neutre' : null
}
const vignette = (r: Rubrique, p: ProduitResume) => {
  const choisi = choisis.value[r.cle]
  if (choisi?.produit.slug === p.slug && choisi.couleur) return choisi.couleur
  return p.couleurs.find(c => c.hex) ?? null
}

const tailles = reactive<Record<Cle, string>>({ haut: '', bas: '', dessus: '', chaussures: '', calot: '' })
const broderie = ref('')
const fil = ref<CouleurFil | null>(null)
const ecriture = ref<Ecriture | null>(null)
// Le tissu qui porte le nom sur le mannequin : la blouse ou le gilet, sinon le haut.
const tissuBrode = computed(() => piece('dessus')?.hex ?? piece('haut')?.hex ?? null)
const brodable = computed(() => RUBRIQUES.some(r => choisis.value[r.cle]?.produit.personnalisable))
const envoi = ref(false)
const erreur = ref('')
const ajoute = ref(false)

async function ajouterTenue() {
  erreur.value = ''
  const pieces = RUBRIQUES.flatMap(r => (choisis.value[r.cle] ? [{ r, choisi: choisis.value[r.cle]! }] : []))
  if (!pieces.length) {
    erreur.value = 'Choisissez au moins une pièce.'
    return
  }
  const sansTaille = pieces.find(({ r, choisi }) => choisi.produit.tailles.length && !tailles[r.cle])
  if (sansTaille) {
    erreur.value = `Choisissez la taille : ${sansTaille.r.titre.toLowerCase()}.`
    return
  }
  envoi.value = true
  try {
    const fiches = await Promise.all(pieces.map(({ choisi }) => appeler<ProduitDetail>(`/api/v1/produits/${choisi.produit.slug}`, { query: apercu.value })))
    const lignes = pieces.map(({ r, choisi }, i) => {
      const fiche = fiches[i]!
      const variante = fiche.variantes.find(v =>
        (v.couleur ?? null) === (fiche.couleurs.length ? choisi.couleur?.nom ?? null : null)
        && (v.taille ?? null) === (fiche.tailles.length ? tailles[r.cle] : null))
      if (fiche.variantes.length && !variante) {
        throw new Error(`${fiche.nom} n'existe pas en ${tailles[r.cle]} dans cette couleur.`)
      }
      return {
        produit_id: fiche.id,
        variante_id: variante?.id ?? null,
        quantite: 1,
        personnalisation: fiche.personnalisable ? broderie.value.trim() || null : null,
        fil: fiche.personnalisable ? fil.value : null,
        ecriture: fiche.personnalisable ? ecriture.value : null,
        couleur: choisi.couleur?.nom ?? null,
        couleur_hex: choisi.couleur?.hex ?? null,
        slug: fiche.slug,
        nom: fiche.nom,
        variante: variante?.libelle ?? null,
        rayon_slug: fiche.rayon_slug,
        prix_indicatif: variante?.prix ?? fiche.prix_public,
      }
    })
    lignes.forEach(ajouter)
    ajoute.value = true
  } catch (e) {
    erreur.value = e instanceof Error && !('status' in e) ? e.message : messageErreur(e)
  } finally {
    envoi.value = false
  }
}

// L'équipe enregistre la tenue composée comme idée proposée aux clients.
const { autorise: equipe } = useEquipe()
const proposition = reactive({ nom: '', description: '', metier: '' })
const proposee = ref<TenueGestion | null>(null)
const { data: metiers } = await useBoutiqueFetch<{ slug: string, nom: string }[]>('/api/v1/metiers')
async function proposer() {
  erreur.value = ''
  proposee.value = null
  try {
    proposee.value = await appeler<TenueGestion>('/api/v1/admin/tenues-proposees', {
      method: 'POST',
      body: {
        nom: proposition.nom,
        description: proposition.description,
        metier: proposition.metier || null,
        pieces: RUBRIQUES.flatMap(r => {
          const choisi = choisis.value[r.cle]
          return choisi ? [{ piece: r.cle, produit_id: choisi.produit.id, couleur: choisi.couleur?.nom ?? null }] : []
        }),
      },
    })
    proposition.nom = ''
    proposition.description = ''
  } catch (e) {
    erreur.value = messageErreur(e)
  }
}

// Lien de partage : construit dans le navigateur, une fois la page affichée (même rendu au
// serveur et à l'hydratation).
const monte = ref(false)
onMounted(() => { monte.value = true })
const partage = computed(() => {
  if (!monte.value || !resume.value.length) return ''
  const adresse = new URL('/composer', window.location.origin)
  for (const [cle, valeur] of Object.entries(requeteActuelle())) adresse.searchParams.set(cle, valeur)
  return `https://wa.me/?text=${encodeURIComponent(`Ma tenue Bibou : ${resume.value.join(', ')}. ${adresse.href}`)}`
})
</script>

<template>
  <section class="conteneur composer">
    <header class="intro">
      <h1>Composer ma tenue</h1>
      <p>Choisissez chaque pièce et sa couleur : le mannequin s'habille au fur et à mesure. Vous pouvez aussi l'habiller avec vos propres photos. Puis ajoutez toute la tenue au panier.</p>
    </header>

    <div v-if="idees?.length" class="idees" role="group" aria-label="Idées de tenues">
      <span class="etiquette">Partir d'une idée :</span>
      <button v-for="i in idees" :key="i.id" type="button" class="idee" @click="partirDe(i)">
        <span class="points" aria-hidden="true">
          <span v-for="p in i.pieces" :key="p.piece" class="point" :style="{ background: p.hex ?? BLANC }" />
        </span>
        {{ i.nom }}
      </button>
    </div>

    <div class="colonnes">
      <div class="apercu carte">
        <ChoixGenre class="genre" />
        <Mannequin v-bind="habits" :libelle="description" :nom="brodable ? broderie : null" :fil="fil" :ecriture="ecriture" />
        <p v-if="photosADemander.length" class="aide discret">Vos photos restent sur votre appareil.</p>
        <p class="total">
          <span>{{ resume.length }} pièce{{ resume.length > 1 ? 's' : '' }}</span>
          <strong>{{ formaterFcfa(total) }}</strong>
        </p>
      </div>

      <div class="rubriques">
        <fieldset v-for="r in RUBRIQUES" :key="r.cle" class="rubrique carte">
          <legend>{{ r.titre }}</legend>
          <div class="articles">
            <label class="article" :class="{ actif: !choisis[r.cle] && !mesPhotos[r.cle] }">
              <input type="radio" :name="r.cle" :checked="!choisis[r.cle] && !mesPhotos[r.cle]" class="visuellement-cache" @change="choisirProduit(r.cle)">
              <span class="vignette aucun" aria-hidden="true">—</span>
              <span class="nom">Sans</span>
            </label>
            <label class="article" :class="{ actif: mesPhotos[r.cle] }">
              <input type="file" accept="image/*" class="visuellement-cache" :aria-label="`Ma photo : ${r.titre}`" @change="prendrePhoto(r, $event)">
              <span class="vignette ma-photo" aria-hidden="true">
                <img v-if="mesPhotos[r.cle]" :src="mesPhotos[r.cle]!.adresse" alt="">
                <svg v-else width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
                  <path d="M4 8h3l2-3h6l2 3h3v11H4z" /><circle cx="12" cy="13" r="3.5" />
                </svg>
              </span>
              <span class="nom">{{ lecture === r.cle ? 'Lecture…' : mesPhotos[r.cle] ? 'Changer ma photo' : 'Ma photo' }}</span>
            </label>
            <label
              v-for="p in articles(r)" :key="p.slug" class="article"
              :class="{ actif: choisis[r.cle]?.produit.slug === p.slug }"
            >
              <input
                type="radio" :name="r.cle" :value="p.slug" :checked="choisis[r.cle]?.produit.slug === p.slug"
                class="visuellement-cache" @change="choisirProduit(r.cle, p.slug)"
              >
              <span class="vignette">
                <IllustrationArticle :forme="forme(p)!" :hex="vignette(r, p)?.hex ?? BLANC" :couleur="vignette(r, p)?.nom" fond />
              </span>
              <span class="nom">{{ p.nom }}</span>
              <span class="prix">{{ p.prix_public ? formaterFcfa(p.prix_public) : '' }}</span>
            </label>
          </div>

          <p v-if="erreurPhoto[r.cle]" class="alerte alerte-erreur" role="alert">{{ erreurPhoto[r.cle] }}</p>
          <div v-if="mesPhotos[r.cle]" class="de-ma-photo">
            <div v-if="r.formes.length > 1" class="couleurs" role="radiogroup" :aria-label="`Sur ma photo : ${r.titre}`">
              <span class="etiquette">C'est</span>
              <label v-for="f in r.formes" :key="f" class="couleur" :class="{ actif: mesPhotos[r.cle]!.forme === f }">
                <input v-model="mesPhotos[r.cle]!.forme" type="radio" :name="`${r.cle}-forme`" :value="f" class="visuellement-cache">
                {{ NOMS_FORMES[f] }}
              </label>
            </div>
            <template v-if="proches[r.cle].length">
              <p class="aide">En boutique, dans cette couleur ou presque :</p>
              <button v-for="a in proches[r.cle]" :key="a.produit.slug" type="button" class="proche" @click="prendreEnBoutique(r.cle, a.produit.slug, a.couleur.nom)">
                <span class="point" :style="{ background: a.couleur.hex }" aria-hidden="true" />
                <span class="proche-nom">{{ a.produit.nom }} <small>{{ a.couleur.nom }}</small></span>
                <strong v-if="a.produit.prix_public">{{ formaterFcfa(a.produit.prix_public) }}</strong>
                <span class="prendre">Prendre</span>
              </button>
            </template>
            <p v-else class="aide">Pas en boutique dans cette couleur. Demandez cette pièce en bas de la page.</p>
            <p v-if="!mesPhotos[r.cle]!.detouree" class="aide">Pour un meilleur rendu, photographiez le vêtement seul, bien à plat, sur un fond uni.</p>
          </div>

          <template v-if="choisis[r.cle]">
            <div v-if="choisis[r.cle]!.produit.couleurs.length > 1" class="couleurs" role="radiogroup" :aria-label="`Couleur : ${r.titre}`">
              <label
                v-for="c in choisis[r.cle]!.produit.couleurs.filter(c => c.hex)" :key="c.nom" class="couleur"
                :class="{ actif: choisis[r.cle]!.couleur?.nom === c.nom }"
              >
                <input
                  type="radio" :name="`${r.cle}-couleur`" :checked="choisis[r.cle]!.couleur?.nom === c.nom" class="visuellement-cache"
                  @change="mettreAJour({ [`${r.cle}_couleur`]: c.nom })"
                >
                <span class="point" :style="{ background: c.hex! }" aria-hidden="true" />
                {{ c.nom }}
                <small v-if="accord(r.cle, c.hex)" class="accord">{{ accord(r.cle, c.hex) }}</small>
              </label>
            </div>
            <p v-else-if="choisis[r.cle]!.couleur" class="aide">Couleur : {{ choisis[r.cle]!.couleur!.nom }}</p>
            <div v-if="choisis[r.cle]!.produit.tailles.length" class="tailles" role="radiogroup" :aria-label="`${r.cle === 'chaussures' ? 'Pointure' : 'Taille'} : ${r.titre}`">
              <span class="etiquette">{{ r.cle === 'chaussures' ? 'Pointure' : 'Taille' }}</span>
              <label v-for="t in choisis[r.cle]!.produit.tailles" :key="t" class="taille" :class="{ actif: tailles[r.cle] === t }">
                <input v-model="tailles[r.cle]" type="radio" :name="`${r.cle}-taille`" :value="t" class="visuellement-cache">
                {{ t }}
              </label>
            </div>
          </template>
        </fieldset>

        <div v-if="brodable" class="broderie carte">
          <TexteABroder v-model:texte="broderie" v-model:fil="fil" v-model:ecriture="ecriture" prefixe="broderie" :tissu="tissuBrode" class="sans-marge">
            <p class="aide">Brodé sur les pièces qui s'y prêtent. Un article brodé est fait pour vous : un acompte est demandé à la confirmation.</p>
          </TexteABroder>
        </div>

        <div class="fin carte">
          <p class="total-fin">Total de la tenue : <strong>{{ formaterFcfa(total) }}</strong></p>
          <button type="button" class="bouton bouton-large" :disabled="envoi" @click="ajouterTenue">
            {{ envoi ? 'Ajout…' : 'Ajouter la tenue au panier' }}
          </button>
          <p v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</p>
          <p v-if="ajoute" class="alerte alerte-succes" role="status">
            Tenue ajoutée au panier. <NuxtLink to="/panier">Voir le panier</NuxtLink>
          </p>
          <a v-if="partage" :href="partage" target="_blank" rel="noopener" class="bouton bouton-secondaire bouton-large">Envoyer ma tenue sur WhatsApp</a>
        </div>

        <DemandeTenue v-if="photosADemander.length" :photos="photosADemander" :proposition="propositionDemande" />

        <!-- Réservé à l'équipe : la session n'est connue que dans le navigateur. -->
        <ClientOnly>
          <form v-if="equipe && resume.length >= 2" class="proposer carte" @submit.prevent="proposer">
            <h2>Proposer cette tenue aux clients</h2>
            <p class="aide">Réservé à l'équipe : la tenue apparaît dans « Idées de tenues » (page Explorer et composeur).</p>
            <div class="champ">
              <label for="nom-tenue">Nom</label>
              <input id="nom-tenue" v-model="proposition.nom" required minlength="3" maxlength="80" placeholder="La tenue du bloc">
            </div>
            <div class="champ">
              <label for="description-tenue">Description (facultatif)</label>
              <input id="description-tenue" v-model="proposition.description" maxlength="300">
            </div>
            <div class="champ">
              <label for="metier-tenue">Métier</label>
              <select id="metier-tenue" v-model="proposition.metier">
                <option value="">Tous les métiers</option>
                <option v-for="m in metiers ?? []" :key="m.slug" :value="m.slug">{{ m.nom }}</option>
              </select>
            </div>
            <button type="submit" class="bouton bouton-secondaire">Enregistrer l'idée de tenue</button>
            <p v-if="proposee" class="alerte alerte-succes" role="status">
              « {{ proposee.nom }} » est proposée aux clients. <NuxtLink to="/gestion/tenues">Voir les tenues proposées</NuxtLink>
            </p>
          </form>
        </ClientOnly>
      </div>
    </div>
  </section>
</template>

<style scoped>
.composer { padding-top: 20px; }
.intro h1 { margin: 0 0 4px; }
.intro p { margin: 0 0 16px; color: var(--texte-doux); max-width: 640px; }
.colonnes { display: grid; gap: 16px; }
.apercu { position: sticky; top: 72px; z-index: 5; overflow: hidden; height: 33vh; min-height: 230px; max-height: 420px; }
.apercu .mannequin { height: 100%; }
.apercu .genre { position: absolute; z-index: 2; left: 10px; top: 10px; }
/* Au téléphone, les deux choix l'un sous l'autre : à côté du visage, pas dessus. */
@media (max-width: 899px) { .apercu .genre { flex-direction: column; border-radius: 22px; } }
.apercu .discret { position: absolute; z-index: 2; left: 10px; bottom: 10px; max-width: 34%; margin: 0; padding: 4px 8px; border-radius: 8px; background: var(--surface); }
.total {
  position: absolute; z-index: 2; right: 10px; bottom: 10px; margin: 0; padding: 6px 12px; display: grid; justify-items: end; gap: 0;
  border-radius: 12px; background: var(--surface); box-shadow: 0 1px 6px rgba(23, 21, 58, 0.16); font-size: 0.85rem; color: var(--texte-doux);
}
.total strong { font-size: 1.15rem; color: var(--texte); }
@media (min-width: 900px) {
  .colonnes { grid-template-columns: minmax(340px, 420px) minmax(0, 1fr); align-items: start; }
  .apercu { top: 150px; height: calc(100vh - 170px); min-height: 480px; max-height: 820px; }
}
.rubriques { display: grid; gap: 12px; min-width: 0; }
.rubrique { margin: 0; padding: 14px; border: 1px solid var(--bordure); display: grid; gap: 10px; min-width: 0; }
.rubrique legend { float: left; width: 100%; padding: 0; font-weight: 750; font-size: 1.05rem; }
.articles { position: relative; display: flex; gap: 8px; overflow-x: auto; padding: 2px 2px 6px; scrollbar-width: thin; }
.article {
  flex: none; width: 104px; display: grid; gap: 3px; padding: 6px; border: 1.5px solid var(--bordure); border-radius: 12px;
  background: var(--surface); cursor: pointer; font-size: 0.8rem; line-height: 1.25; align-content: start;
}
.article.actif { border-color: var(--primaire); box-shadow: 0 0 0 1px var(--primaire); }
.article:focus-within { outline: 3px solid var(--accent); outline-offset: 2px; }
.vignette { display: grid; place-items: center; aspect-ratio: 4 / 5; border-radius: 8px; overflow: hidden; background: var(--fond-doux); }
.vignette.aucun { color: var(--texte-doux); font-size: 1.4rem; }
.article .nom { font-weight: 650; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.article .prix { color: var(--texte-doux); }
.ma-photo { border: 1.5px dashed var(--primaire); color: var(--primaire); }
.ma-photo img { width: 100%; height: 100%; object-fit: contain; }
.de-ma-photo { display: grid; gap: 8px; }
.de-ma-photo p { margin: 0; }
.proche {
  display: flex; align-items: center; gap: 10px; width: 100%; min-height: 46px; padding: 6px 12px; border: 1.5px solid var(--bordure); border-radius: 12px;
  background: var(--surface); color: var(--texte); font: inherit; font-size: 0.92rem; text-align: left; cursor: pointer;
}
.proche:hover { border-color: var(--primaire); }
.proche .point { flex: none; }
.proche-nom { flex: 1; min-width: 0; }
.proche small { color: var(--texte-doux); }
.prendre { color: var(--primaire); font-weight: 700; }
.couleurs, .tailles { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
.couleur, .taille {
  display: inline-flex; align-items: center; gap: 6px; min-height: 40px; padding: 0 12px; border: 1.5px solid var(--bordure);
  border-radius: 999px; background: var(--surface); cursor: pointer; font-size: 0.88rem; font-weight: 600;
}
.couleur.actif, .taille.actif { border-color: var(--primaire); background: var(--primaire-clair); color: var(--primaire-fonce); }
.couleur:focus-within, .taille:focus-within { outline: 3px solid var(--accent); outline-offset: 2px; }
.point { width: 16px; height: 16px; border-radius: 50%; box-shadow: inset 0 0 0 1px rgba(23, 21, 58, 0.25); }
.accord { color: var(--succes); font-weight: 700; font-size: 0.75rem; }
.etiquette { font-size: 0.85rem; font-weight: 650; margin-right: 4px; }
.taille { min-width: 46px; justify-content: center; }
.broderie { padding: 14px; margin: 0; }
.broderie .sans-marge { margin: 0; }
.idees { position: relative; display: flex; gap: 8px; align-items: center; overflow-x: auto; padding: 2px 2px 10px; margin-bottom: 4px; scrollbar-width: thin; }
.idees .etiquette { flex: none; }
.idee {
  flex: none; display: inline-flex; align-items: center; gap: 8px; min-height: 40px; padding: 0 12px; border: 1.5px solid var(--bordure);
  border-radius: 999px; background: var(--surface); color: var(--texte); font: inherit; font-size: 0.88rem; font-weight: 600; cursor: pointer;
}
.idee:hover { border-color: var(--primaire); }
.idee:focus-visible { outline: 3px solid var(--accent); outline-offset: 2px; }
.points { display: inline-flex; gap: 3px; }
.idee .point { width: 12px; height: 12px; }
.proposer { padding: 14px; display: grid; gap: 4px; }
.proposer h2 { margin: 0; font-size: 1.05rem; }
.proposer .bouton { justify-self: start; }
.fin { padding: 14px; display: grid; gap: 10px; }
.fin p { margin: 0; }
.total-fin { font-size: 1.05rem; }
</style>
