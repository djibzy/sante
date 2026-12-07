<script setup lang="ts">
import type { KitCampagne, ModeleKit, Role } from '~/types/campagnes'

// Le kit de la campagne : des cadres et des bandeaux à poser sur ses photos et ses vidéos, aux
// couleurs de la campagne. Chacun choisit un modèle, une variante, adapte les textes, puis
// télécharge l'image (PNG transparent), ou tout le kit d'un coup avec son mode d'emploi.
useSeoMeta({ title: 'Kit de la campagne', robots: 'noindex' })
const TOUS: Role[] = ['proprietaire', 'direction', 'responsable_benevoles', 'benevole', 'partenaire']
const route = useRoute()
const reference = computed(() => String(route.params.reference).toUpperCase())
const { appeler, telecharger } = useApiCampagnes()
const { quandPret } = useMoi()

const kit = ref<KitCampagne | null>(null)
const choisi = ref('')
const variante = ref('couleur')
const textes = reactive({ ligne1: '', ligne2: '' })
const vignettes = ref<Record<string, string>>({})
const apercu = ref('')
const erreur = ref('')
const chargement = ref(false)

// Les modèles rangés par groupe, dans l'ordre où le service les donne.
const familles = computed(() => {
  const groupes: { nom: string; modeles: ModeleKit[] }[] = []
  for (const m of kit.value?.modeles ?? []) {
    const groupe = groupes.find(g => g.nom === m.famille)
    if (groupe) groupe.modeles.push(m)
    else groupes.push({ nom: m.famille, modeles: [m] })
  }
  return groupes
})
const modele = computed<ModeleKit | undefined>(() => kit.value?.modeles.find(m => m.code === choisi.value))
const vertical = computed(() => !!modele.value && modele.value.hauteur > modele.value.largeur)

function chemin(code: string, avecTextes: boolean) {
  const params = new URLSearchParams({ variante: variante.value })
  if (avecTextes) {
    if (textes.ligne1.trim()) params.set('ligne1', textes.ligne1.trim())
    if (textes.ligne2.trim()) params.set('ligne2', textes.ligne2.trim())
  }
  return `/api/v1/campagnes/${reference.value}/kit/${code}.png?${params}`
}

async function image(code: string, avecTextes: boolean): Promise<string> {
  const blob = await appeler<Blob>(chemin(code, avecTextes), { responseType: 'blob' })
  return URL.createObjectURL(blob)
}

function liberer(adresse: string) {
  if (adresse) URL.revokeObjectURL(adresse)
}

async function chargerVignettes() {
  if (!kit.value) return
  const anciennes = vignettes.value
  try {
    // Quatre à la fois : les vignettes arrivent vite sans charger le serveur d'un coup.
    const nouvelles: Record<string, string> = {}
    const file = [...kit.value.modeles]
    await Promise.all(Array.from({ length: 4 }, async () => {
      for (let m = file.shift(); m; m = file.shift()) nouvelles[m.code] = await image(m.code, false)
    }))
    vignettes.value = nouvelles
    Object.values(anciennes).forEach(liberer)
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

async function chargerApercu() {
  if (!choisi.value) return
  chargement.value = true
  try {
    const adresse = await image(choisi.value, true)
    liberer(apercu.value)
    apercu.value = adresse
    erreur.value = ''
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    chargement.value = false
  }
}

quandPret(async () => {
  try {
    kit.value = await appeler<KitCampagne>(`/api/v1/campagnes/${reference.value}/kit`)
    choisi.value = kit.value.modeles[0]?.code ?? ''
    await chargerVignettes()
    await chargerApercu()
  } catch (e) {
    erreur.value = messageApi(e)
  }
}, TOUS)

// L'aperçu suit les choix, sans redessiner à chaque lettre tapée.
let attente: ReturnType<typeof setTimeout> | undefined
watch([choisi, () => textes.ligne1, () => textes.ligne2], () => {
  clearTimeout(attente)
  attente = setTimeout(chargerApercu, 700)
})
watch(variante, async () => {
  await chargerApercu()
  await chargerVignettes()
})
function choisir(code: string) {
  if (code !== choisi.value) Object.assign(textes, { ligne1: '', ligne2: '' })
  choisi.value = code
}
onBeforeUnmount(() => {
  clearTimeout(attente)
  liberer(apercu.value)
  Object.values(vignettes.value).forEach(liberer)
})

async function telechargerModele() {
  if (!choisi.value) return
  erreur.value = ''
  try {
    await telecharger(chemin(choisi.value, true), `${reference.value}_${choisi.value}_${variante.value}.png`)
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

async function toutLeKit() {
  erreur.value = ''
  try {
    await telecharger(`/api/v1/campagnes/${reference.value}/kit.zip`, `kit-${reference.value}.zip`)
  } catch (e) {
    erreur.value = messageApi(e)
  }
}
</script>

<template>
  <section class="conteneur">
    <AccesRole :roles="TOUS">
      <MarqueCampagne v-if="kit" :reference="kit.campagne.reference" :nom="kit.campagne.nom" :identite="kit.identite" niveau="h1" />
      <h2 class="titre">Kit de la campagne</h2>
      <p class="aide">
        Des cadres et des bandeaux aux couleurs de la campagne, à poser sur vos photos et vos vidéos (dans CapCut,
        TikTok, Reels ou WhatsApp). La partie transparente laisse voir votre image. Choisissez un modèle, adaptez
        les textes, puis téléchargez.
        <template v-if="kit?.mot_diese"> Mot-dièse de la campagne : <strong>{{ kit.mot_diese }}</strong>.</template>
      </p>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>

      <template v-if="kit">
        <p class="aide">{{ kit.modeles.length }} modèles, chacun en {{ Object.keys(kit.variantes).length }} variantes.</p>
        <div role="radiogroup" aria-label="Modèle">
          <template v-for="g in familles" :key="g.nom">
            <h3 class="famille">{{ g.nom }}</h3>
            <div class="modeles">
              <button
                v-for="m in g.modeles" :key="m.code" type="button" class="modele" role="radio"
                :aria-checked="m.code === choisi" @click="choisir(m.code)"
              >
                <span class="vignette damier"><img v-if="vignettes[m.code]" :src="vignettes[m.code]" alt=""></span>
                <strong>{{ m.titre }}</strong>
                <span class="aide">{{ m.usage }} · {{ m.largeur }} × {{ m.hauteur }}</span>
              </button>
            </div>
          </template>
        </div>

        <div v-if="modele" class="atelier">
          <div class="grand damier" :class="{ vertical }" :aria-busy="chargement">
            <img v-if="apercu" :src="apercu" :alt="`Aperçu : ${modele.titre}`">
          </div>
          <form class="carte fiche reglages" @submit.prevent="telechargerModele">
            <h3>{{ modele.titre }}</h3>
            <fieldset>
              <legend>Variante</legend>
              <label v-for="(libelle, code) in kit.variantes" :key="code" class="case">
                <input v-model="variante" type="radio" name="variante" :value="code"><span>{{ libelle }}</span>
              </label>
            </fieldset>
            <div class="champ">
              <label for="kit-ligne1">{{ modele.ligne1 }}</label>
              <input id="kit-ligne1" v-model="textes.ligne1" maxlength="60" placeholder="Texte proposé si vide">
            </div>
            <div class="champ">
              <label for="kit-ligne2">{{ modele.ligne2 }}</label>
              <input id="kit-ligne2" v-model="textes.ligne2" maxlength="60" placeholder="Texte proposé si vide">
            </div>
            <p class="aide">Laissez vide pour garder le texte proposé. Un texte trop long rapetisse pour tenir.</p>
            <div class="actions">
              <button type="submit" class="bouton">Télécharger cette image (PNG)</button>
              <button type="button" class="bouton bouton-secondaire" @click="toutLeKit">Tout le kit (ZIP)</button>
            </div>
          </form>
        </div>
      </template>
    </AccesRole>
  </section>
</template>

<style scoped>
.titre { margin: 16px 0 4px; }
.famille { margin: 18px 0 0; font-size: 1.05rem; }
.modeles { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 10px; margin: 8px 0 0; }
.modele { display: flex; flex-direction: column; gap: 4px; padding: 8px; text-align: left; font: inherit; color: inherit; background: var(--fond, #fff); border: 1.5px solid var(--bordure); border-radius: 10px; cursor: pointer; }
.modele[aria-checked='true'] { border-color: var(--texte); background: var(--fond-doux); }
.vignette { display: flex; align-items: center; justify-content: center; height: 150px; border-radius: 6px; overflow: hidden; }
.vignette img { max-width: 100%; max-height: 100%; }
/* Un damier gris : on voit ce qui est transparent, comme dans un logiciel d'image. */
.damier { background-color: #9aa3ab; background-image: linear-gradient(45deg, #b8bfc5 25%, transparent 25%, transparent 75%, #b8bfc5 75%), linear-gradient(45deg, #b8bfc5 25%, transparent 25%, transparent 75%, #b8bfc5 75%); background-size: 24px 24px; background-position: 0 0, 12px 12px; }
.atelier { margin-top: 20px; display: grid; grid-template-columns: minmax(0, 1fr) minmax(260px, 340px); gap: 16px; align-items: start; }
.grand { display: flex; align-items: center; justify-content: center; min-height: 240px; border-radius: 10px; overflow: hidden; }
.grand img { width: 100%; height: auto; }
.grand.vertical img { width: auto; max-height: 70vh; }
.grand[aria-busy='true'] img { opacity: .6; }
.reglages h3 { margin-top: 0; }
fieldset { margin: 0 0 10px; padding: 0; border: 0; }
legend { font-weight: 700; margin-bottom: 4px; }
.actions { display: flex; flex-wrap: wrap; gap: 8px; }
@media (max-width: 720px) { .atelier { grid-template-columns: 1fr; } }
</style>
