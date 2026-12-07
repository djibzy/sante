<script setup lang="ts">
import type { Fichier, ListeFichiers, LogosAttestation, RoleLogo } from '~/types/campagnes'

// Les logos de plus sur l'attestation : la structure qui porte la campagne, le symbole du thème
// (le ruban, par exemple) et jusqu'à quatre partenaires. Un partenaire ne paraît qu'avec son
// accord écrit, noté ici. Les images viennent des fichiers de la campagne.
const props = defineProps<{ reference: string; revision: number }>()
const emit = defineEmits<{ revision: [revision: number] }>()
const { appeler } = useApiCampagnes()

interface Ligne { fichier_id: string; role: RoleLogo; nom: string; accord: string; fichier: string; imprime: boolean }
const lignes = ref<Ligne[]>([])
const roles = ref<Record<RoleLogo, string>>({ porteur: '', theme: '', partenaire: '' })
const maximum = ref<Record<RoleLogo, number>>({ porteur: 1, theme: 1, partenaire: 4 })
const images = ref<Fichier[]>([])
const attestationFichier = ref('')
const nouveau = reactive({ fichier: null as File | null, atteste: false })
const champFichier = ref<HTMLInputElement | null>(null)
const erreur = ref('')
const message = ref('')
const envoi = ref(false)

function depuis(reponse: LogosAttestation) {
  lignes.value = reponse.logos.map(l => ({ ...l }))
  roles.value = reponse.roles
  maximum.value = reponse.maximum
}

async function charger() {
  try {
    depuis(await appeler<LogosAttestation>(`/api/v1/campagnes/${props.reference}/logos-attestation`))
    const liste = await appeler<ListeFichiers>(`/api/v1/campagnes/${props.reference}/fichiers`)
    images.value = liste.fichiers.filter(f => f.type.startsWith('image/'))
    attestationFichier.value = liste.attestation
  } catch (e) {
    erreur.value = messageApi(e)
  }
}
onMounted(charger)

const nombre = (role: RoleLogo) => lignes.value.filter(l => l.role === role).length
const ajoutables = computed(() => (Object.keys(roles.value) as RoleLogo[]).filter(r => nombre(r) < maximum.value[r]))

function ajouter(role: RoleLogo) {
  lignes.value.push({ fichier_id: images.value[0]?.id ?? '', role, nom: '', accord: '', fichier: '', imprime: false })
}

function retirer(index: number) {
  lignes.value.splice(index, 1)
}

function monter(index: number) {
  if (index < 1) return
  const [ligne] = lignes.value.splice(index, 1)
  lignes.value.splice(index - 1, 0, ligne!)
}

function choisirFichier(evenement: Event) {
  nouveau.fichier = (evenement.target as HTMLInputElement).files?.[0] ?? null
}

async function deposer() {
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
    const depose = await appeler<Fichier>(`/api/v1/campagnes/${props.reference}/fichiers`, { method: 'POST', body: corps })
    if (!depose.type.startsWith('image/')) throw new Error('Le logo doit être une image (PNG, JPEG ou WebP).')
    Object.assign(nouveau, { fichier: null, atteste: false })
    if (champFichier.value) champFichier.value.value = ''
    await charger()
    message.value = `Image « ${depose.nom} » déposée : choisissez-la dans la liste, puis enregistrez.`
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
    const reponse = await appeler<LogosAttestation>(`/api/v1/campagnes/${props.reference}/logos-attestation`, {
      method: 'PUT',
      body: {
        logos: lignes.value.map(({ fichier_id, role, nom, accord }) => ({ fichier_id, role, nom, accord })),
        revision_attendue: props.revision,
      },
    })
    depuis(reponse)
    emit('revision', reponse.revision)
    message.value = 'Logos enregistrés : ils apparaissent sur les attestations et dans le kit de la campagne.'
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    envoi.value = false
  }
}

</script>

<template>
  <form class="carte fiche logos-form" @submit.prevent="enregistrer">
    <h2>Logos sur l'attestation</h2>
    <p class="aide">
      En plus du logo de la campagne : la structure qui la porte (en haut à droite), le symbole du thème
      (à côté du logo de la campagne) et jusqu'à quatre partenaires (en bas, « En partenariat avec »).
      Un partenaire n'apparaît qu'une fois son accord écrit noté.
    </p>
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <p v-if="message" class="alerte alerte-succes" role="status">{{ message }}</p>

    <p v-if="!lignes.length" class="aide">Aucun logo de plus pour l'instant.</p>
    <ol class="logos">
      <li v-for="(l, i) in lignes" :key="i" class="logo-ligne">
        <div class="entete-ligne">
          <strong>{{ roles[l.role] }}</strong>
          <span v-if="l.fichier && !l.imprime" class="aide erreur">Ne s'imprime pas encore</span>
          <span v-else-if="l.fichier_id && !images.some(f => f.id === l.fichier_id)" class="aide erreur">Image retirée : choisissez-en une autre</span>
          <span class="outils">
            <button v-if="i > 0" type="button" class="bouton bouton-discret" :aria-label="`Monter ${roles[l.role]}`" @click="monter(i)">Monter</button>
            <button type="button" class="bouton bouton-discret" @click="retirer(i)">Retirer</button>
          </span>
        </div>
        <div class="deux">
          <div class="champ">
            <label :for="`logo-image-${i}`">Image</label>
            <select :id="`logo-image-${i}`" v-model="l.fichier_id" required>
              <option value="" disabled>Choisir une image</option>
              <option v-for="f in images" :key="f.id" :value="f.id">{{ f.nom }}</option>
            </select>
          </div>
          <div class="champ">
            <label :for="`logo-nom-${i}`">Nom de la structure</label>
            <input :id="`logo-nom-${i}`" v-model="l.nom" maxlength="120" :required="l.role === 'partenaire'" :placeholder="l.role === 'theme' ? 'Ruban rouge (facultatif)' : 'Nom de la structure'">
          </div>
        </div>
        <div v-if="l.role === 'partenaire'" class="champ">
          <label :for="`logo-accord-${i}`">Accord écrit du partenaire</label>
          <input :id="`logo-accord-${i}`" v-model="l.accord" maxlength="200" required placeholder="Courrier du 28 novembre 2026, signé par…">
          <span class="aide">Obligatoire : aucun partenaire n'est affiché avant son accord écrit.</span>
        </div>
      </li>
    </ol>

    <div v-if="ajoutables.length" class="actions">
      <button v-for="r in ajoutables" :key="r" type="button" class="bouton bouton-secondaire" :disabled="!images.length" @click="ajouter(r)">
        Ajouter : {{ roles[r].toLowerCase() }}
      </button>
    </div>
    <p v-if="!images.length" class="aide">Déposez d'abord une image ci-dessous.</p>

    <details class="depot">
      <summary>Déposer une image de logo</summary>
      <p class="aide">Un PNG sur fond transparent se lit le mieux. Un logo blanc est posé tout seul sur une plaque sombre.</p>
      <div class="champ">
        <label for="logo-attestation-fichier">Image (PNG, JPEG ou WebP)</label>
        <input id="logo-attestation-fichier" ref="champFichier" type="file" accept="image/png,image/jpeg,image/webp" @change="choisirFichier">
      </div>
      <label class="case"><input v-model="nouveau.atteste" type="checkbox"><span>{{ attestationFichier }}</span></label>
      <button type="button" class="bouton bouton-secondaire" :disabled="!nouveau.fichier || !nouveau.atteste || envoi" @click="deposer">Déposer cette image</button>
    </details>

    <div class="actions">
      <button type="submit" class="bouton" :disabled="envoi">Enregistrer les logos</button>
    </div>
  </form>
</template>

<style scoped>
.logos-form { margin-top: 24px; }
.logos-form h2 { margin-top: 0; }
.logos { list-style: none; margin: 12px 0; padding: 0; display: grid; gap: 10px; }
.logo-ligne { padding: 10px 12px; border: 1.5px solid var(--bordure); border-radius: 10px; }
.entete-ligne { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-bottom: 6px; }
.outils { margin-left: auto; display: flex; gap: 4px; }
.aide.erreur { color: var(--danger); font-weight: 600; }
.deux { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 0 14px; }
.depot { margin-top: 12px; }
.depot summary { cursor: pointer; font-weight: 600; color: var(--primaire-fonce); }
.actions { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 12px; }
</style>
