<script setup lang="ts">
import type { Campagne, Fichier, ListeFichiers } from '~/types/campagnes'

// L'identité de la campagne (logo, couleur, slogan) et le signataire de ses attestations.
// L'aperçu change à mesure que l'on choisit ; l'exemple d'attestation se télécharge en PDF.
const props = defineProps<{ campagne: Campagne }>()
const emit = defineEmits<{ enregistree: [campagne: Campagne] }>()
const { appeler, telecharger } = useApiCampagnes()
const ref_ = computed(() => props.campagne.reference)

const form = reactive({ slogan: '', mot_diese: '', couleur: '', logo_id: '', signataire_nom: '', signataire_fonction: '' })
const images = ref<Fichier[]>([])
const attestationFichier = ref('')
const nouveau = reactive({ fichier: null as File | null, atteste: false })
const champFichier = ref<HTMLInputElement | null>(null)
const erreur = ref('')
const message = ref('')
const envoi = ref(false)

function depuisCampagne(c: Campagne) {
  Object.assign(form, {
    slogan: c.identite.slogan, mot_diese: c.identite.mot_diese ?? '', couleur: c.identite.couleur, logo_id: c.logo_id ?? '',
    signataire_nom: c.signataire_nom ?? '', signataire_fonction: c.signataire_fonction ?? '',
  })
}
depuisCampagne(props.campagne)

async function chargerImages() {
  try {
    const liste = await appeler<ListeFichiers>(`/api/v1/campagnes/${ref_.value}/fichiers`)
    images.value = liste.fichiers.filter(f => f.type.startsWith('image/'))
    attestationFichier.value = liste.attestation
  } catch (e) {
    erreur.value = messageApi(e)
  }
}
onMounted(chargerImages)

const couleurLibre = computed({
  get: () => form.couleur || '#177a4a',
  set: (valeur: string) => { form.couleur = valeur.toLowerCase() },
})
const tropClaire = computed(() => !!form.couleur && contrasteBlanc(form.couleur) < 4.5)
const apercu = computed(() => ({ slogan: form.slogan.trim(), couleur: form.couleur, logo: !!form.logo_id }))
// L'aperçu relit le logo quand on en choisit un autre.
const versionLogo = computed(() => form.logo_id)

function choisirFichier(evenement: Event) {
  nouveau.fichier = (evenement.target as HTMLInputElement).files?.[0] ?? null
}

async function deposerLogo() {
  if (!nouveau.fichier) return
  erreur.value = message.value = ''
  envoi.value = true
  try {
    const corps = new FormData()
    corps.append('fichier', nouveau.fichier)
    corps.append('categorie', 'identite')
    corps.append('pour_benevoles', 'false')
    corps.append('pour_partenaires', 'false')
    corps.append('atteste', String(nouveau.atteste))
    const depose = await appeler<Fichier>(`/api/v1/campagnes/${ref_.value}/fichiers`, { method: 'POST', body: corps })
    if (!depose.type.startsWith('image/')) throw new Error('Le logo doit être une image (PNG, JPEG ou WebP).')
    form.logo_id = depose.id
    Object.assign(nouveau, { fichier: null, atteste: false })
    if (champFichier.value) champFichier.value.value = ''
    message.value = 'Logo déposé. Enregistrez pour l\'utiliser.'
    await chargerImages()
  } catch (e) {
    erreur.value = e instanceof Error && !('status' in e) ? e.message : messageApi(e)
  } finally {
    envoi.value = false
  }
}

async function enregistrer() {
  erreur.value = message.value = ''
  envoi.value = true
  try {
    const campagne = await appeler<Campagne>(`/api/v1/campagnes/${ref_.value}/identite`, {
      method: 'PUT',
      body: { ...form, logo_id: form.logo_id || null, revision_attendue: props.campagne.revision },
    })
    depuisCampagne(campagne)
    message.value = 'Identité enregistrée : elle apparaît sur les pages de la campagne et sur les attestations.'
    emit('enregistree', campagne)
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    envoi.value = false
  }
}

async function exemple() {
  erreur.value = ''
  try {
    await telecharger(`/api/v1/campagnes/${ref_.value}/attestation-exemple`, `attestation-exemple-${ref_.value}.pdf`)
  } catch (e) {
    erreur.value = messageApi(e)
  }
}
</script>

<template>
  <form class="carte fiche identite-form" @submit.prevent="enregistrer">
    <h2>Identité et attestations</h2>
    <p class="aide">
      Le logo, la couleur et le slogan font reconnaître la campagne : en tête de ses pages, sur l'écran
      des bénévoles, sur la page d'inscription et sur les attestations. Enregistrez d'abord, puis
      téléchargez l'exemple pour voir l'attestation telle qu'elle sera imprimée.
    </p>
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <p v-if="message" class="alerte alerte-succes" role="status">{{ message }}</p>

    <div class="apercu" aria-label="Aperçu">
      <MarqueCampagne :reference="campagne.reference" :nom="campagne.nom" :identite="apercu" niveau="p" :key="versionLogo" />
    </div>

    <fieldset>
      <legend>Logo</legend>
      <div class="champ">
        <label for="logo">Image de la campagne</label>
        <select id="logo" v-model="form.logo_id">
          <option value="">Pas de logo : les initiales de la campagne</option>
          <option v-for="f in images" :key="f.id" :value="f.id">{{ f.nom }}</option>
        </select>
        <span class="aide">Une image carrée, sur fond blanc ou transparent, se lit le mieux.</span>
      </div>
      <details class="depot">
        <summary>Déposer un nouveau logo</summary>
        <div class="champ">
          <label for="nouveau-logo">Image (PNG, JPEG ou WebP)</label>
          <input id="nouveau-logo" ref="champFichier" type="file" accept="image/png,image/jpeg,image/webp" @change="choisirFichier">
        </div>
        <label class="case"><input v-model="nouveau.atteste" type="checkbox"><span>{{ attestationFichier }}</span></label>
        <button type="button" class="bouton bouton-secondaire" :disabled="!nouveau.fichier || !nouveau.atteste || envoi" @click="deposerLogo">Déposer ce logo</button>
      </details>
    </fieldset>

    <fieldset>
      <legend>Couleur</legend>
      <div class="nuancier" role="radiogroup" aria-label="Couleur de la campagne">
        <label class="teinte">
          <input v-model="form.couleur" type="radio" name="couleur" value="">
          <span class="pastille-couleur" style="background: #177a4a" />
          <span>Celle de l'organisation</span>
        </label>
        <label v-for="c in COULEURS_CAMPAGNE" :key="c.valeur" class="teinte">
          <input v-model="form.couleur" type="radio" name="couleur" :value="c.valeur">
          <span class="pastille-couleur" :style="{ background: c.valeur }" />
          <span>{{ c.nom }}</span>
        </label>
      </div>
      <div class="champ libre">
        <label for="couleur-libre">Ou votre couleur</label>
        <input id="couleur-libre" v-model="couleurLibre" type="color">
        <span class="aide" :class="{ erreur: tropClaire }">
          {{ tropClaire ? 'Trop claire : un texte blanc ne se lirait pas dessus. Choisissez une teinte plus foncée.' : 'Une teinte foncée, pour que le texte blanc reste lisible.' }}
        </span>
      </div>
    </fieldset>

    <div class="champ">
      <label for="slogan">Slogan</label>
      <input id="slogan" v-model="form.slogan" maxlength="120" placeholder="Informé, protégé : parlons-en">
    </div>
    <div class="champ">
      <label for="mot-diese">Mot-dièse</label>
      <input id="mot-diese" v-model="form.mot_diese" maxlength="60" placeholder="#ParlonsVIH" autocapitalize="off">
      <span class="aide">Écrit d'avance dans chaque nouvelle publication, et sur le kit de la campagne.</span>
    </div>

    <fieldset>
      <legend>Qui signe les attestations</legend>
      <div class="deux">
        <div class="champ">
          <label for="signataire-fonction">Fonction</label>
          <input id="signataire-fonction" v-model="form.signataire_fonction" maxlength="100" placeholder="Coordinateur de la campagne">
        </div>
        <div class="champ">
          <label for="signataire-nom">Nom</label>
          <input id="signataire-nom" v-model="form.signataire_nom" maxlength="120" placeholder="Prénom Nom">
        </div>
      </div>
      <span class="aide">Imprimés au-dessus de la signature et du cachet. Si le professionnel qui relit les messages a donné son accord, son nom figure aussi en bas de l'attestation.</span>
    </fieldset>

    <div class="actions">
      <button type="submit" class="bouton" :disabled="envoi || tropClaire">Enregistrer l'identité</button>
      <button type="button" class="bouton bouton-secondaire" @click="exemple">Voir une attestation d'exemple (PDF)</button>
    </div>
  </form>
</template>

<style scoped>
.identite-form { margin-top: 24px; }
.identite-form h2 { margin-top: 0; }
fieldset { margin: 14px 0; padding: 0; border: 0; }
legend { margin-bottom: 6px; font-weight: 700; }
.apercu { margin: 12px 0; }
.nuancier { display: grid; grid-template-columns: repeat(auto-fill, minmax(130px, 1fr)); gap: 6px; }
.teinte { display: flex; align-items: center; gap: 8px; padding: 6px 8px; border: 1.5px solid var(--bordure); border-radius: 10px; cursor: pointer; }
.teinte:has(input:checked) { border-color: var(--texte); background: var(--fond-doux); }
.teinte input { margin: 0; }
.pastille-couleur { flex: none; width: 22px; height: 22px; border-radius: 50%; }
.libre { margin-top: 10px; }
.libre input[type='color'] { width: 64px; height: 38px; padding: 2px; }
.aide.erreur { color: var(--danger); font-weight: 600; }
.depot { margin-top: 8px; }
.depot summary { cursor: pointer; font-weight: 600; color: var(--primaire-fonce); }
.deux { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 0 14px; }
.actions { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 12px; }
</style>
