<script setup lang="ts">
import type { Comptage, MissionDigitale, Releve } from '~/types/campagnes'

// « Mes compteurs du soir » : toutes les publications dont les preuves sont ouvertes, sur un seul
// écran, envoyées d'un seul bouton. Pour chacune, seulement les compteurs (repris du dernier
// relevé, puisqu'ils sont cumulatifs), le lien si le réseau en donne un et qu'il manque, et une
// capture facultative. Le jour et l'heure de publication viennent de « J'ai publié » ; une
// publication pas encore marquée se coche ici. Rien n'est envoyé pour une ligne qui n'a pas changé.
const props = defineProps<{ missions: MissionDigitale[]; campagne: string }>()
const emit = defineEmits<{ envoye: [] }>()
const { appeler } = useApiCampagnes()

interface Ligne {
  publie: boolean
  lien: string
  mesures: Record<string, Comptage>
  capture: File | null
}
const lignes = reactive<Record<string, Ligne>>({})
const erreur = ref('')
const message = ref('')
const envoi = ref(false)
const ouvert = ref(false)

/** Les publications à déclarer : le jour est venu, la mission n'est pas annulée, les preuves sont ouvertes. */
const aDeclarer = computed(() => props.missions.filter(m =>
  m.statut !== 'annulee' && m.rapports_ouverts && m.jour <= aujourdHui()))

function preparer() {
  for (const m of aDeclarer.value) {
    const r = m.releve
    lignes[m.id] = {
      publie: !!r,
      lien: r?.lien_publication ?? '',
      mesures: Object.fromEntries(m.mesures.map(x => [x.cle, r?.mesures[x.cle] ?? null])),
      capture: null,
    }
  }
}
watch(aDeclarer, preparer, { immediate: true })

const id = (m: MissionDigitale, suffixe: string) => `soir-${m.id}-${suffixe}`
const memes = (a: Record<string, Comptage>, b: Record<string, Comptage>) =>
  Object.keys({ ...a, ...b }).every(k => (a[k] ?? null) === (b[k] ?? null))

/** Une ligne à envoyer : publiée, et quelque chose de neuf (marque, compteur, lien, capture). */
function aChange(m: MissionDigitale): boolean {
  const l = lignes[m.id]
  if (!l?.publie) return false
  const r = m.releve
  if (!r || l.capture) return true
  const avant = Object.fromEntries(m.mesures.map(x => [x.cle, r.mesures[x.cle] ?? null]))
  return !memes(l.mesures, avant) || (l.lien.trim() !== '' && l.lien.trim() !== r.lien_publication)
}
const nombre = computed(() => aDeclarer.value.filter(aChange).length)

function choisirCapture(m: MissionDigitale, evenement: Event) {
  const l = lignes[m.id]
  if (l) l.capture = (evenement.target as HTMLInputElement).files?.[0] ?? null
}

async function envoyer() {
  erreur.value = message.value = ''
  envoi.value = true
  const maintenant = new Date().toISOString()
  let faits = 0
  const ratees: string[] = []
  // Une publication à la fois : une erreur sur l'une n'empêche pas les autres.
  for (const m of aDeclarer.value.filter(aChange)) {
    const l = lignes[m.id]!
    try {
      const releve = await appeler<Releve>('/api/v1/espace-benevole/digital/releves', {
        method: 'POST',
        body: {
          affectation_id: m.id,
          publie_le: m.releve?.publie_le ?? maintenant,
          observe_le: maintenant,
          lien_publication: m.lien_possible ? (l.lien.trim() || m.releve?.lien_publication || '') : '',
          mesures: Object.fromEntries(Object.entries(l.mesures).filter(([, v]) => v !== null)),
          compte_rendu: m.releve?.compte_rendu ?? '',
          revision_attendue: m.releve?.revision ?? 0,
        },
      })
      if (l.capture) {
        const corps = new FormData()
        corps.append('fichier', l.capture)
        await appeler(`/api/v1/espace-benevole/digital/releves/${releve.id}/capture`, { method: 'POST', body: corps })
      }
      faits++
    } catch (e) {
      ratees.push(`${m.nom_reseau} : ${messageApi(e)}`)
    }
  }
  envoi.value = false
  if (faits) message.value = `${faits} publication${faits > 1 ? 's' : ''} déclarée${faits > 1 ? 's' : ''}. La direction relira.`
  if (ratees.length) erreur.value = `Pas envoyé : ${ratees.join(' ; ')}`
  emit('envoye')
}
</script>

<template>
  <section v-if="aDeclarer.length" :id="`compteurs-${campagne}`" class="carte soir" :aria-labelledby="`titre-soir-${campagne}`">
    <h3 :id="`titre-soir-${campagne}`">Mes compteurs du soir</h3>
    <p class="aide">
      {{ aDeclarer.length }} publication{{ aDeclarer.length > 1 ? 's' : '' }} à déclarer, sur un seul écran.
      Les chiffres de la dernière fois sont déjà remplis : changez seulement ce qui a bougé.
    </p>
    <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <button v-if="!ouvert" type="button" class="bouton" @click="ouvert = true">Déclarer mes compteurs</button>
    <form v-else @submit.prevent="envoyer">
      <fieldset v-for="m in aDeclarer" :key="m.id" class="publication">
        <legend>{{ m.nom_reseau }} · {{ m.nom_format }} <span class="aide">{{ m.titre }}</span></legend>
        <template v-if="lignes[m.id]">
          <label v-if="!m.releve" class="case">
            <input v-model="lignes[m.id]!.publie" type="checkbox"> Je l'ai publiée
          </label>
          <template v-if="lignes[m.id]!.publie">
            <div class="compteurs">
              <ChampComptage
                v-for="x in m.mesures" :key="x.cle" v-model="lignes[m.id]!.mesures[x.cle]"
                :identifiant="id(m, x.cle)" :libelle="x.libelle"
              />
            </div>
            <div v-if="m.lien_possible && !m.releve?.lien_publication" class="champ">
              <label :for="id(m, 'lien')">Lien public (facultatif)</label>
              <input :id="id(m, 'lien')" v-model="lignes[m.id]!.lien" type="url" maxlength="1500" placeholder="https://…">
            </div>
            <div class="champ">
              <label :for="id(m, 'capture')">{{ m.releve?.capture ? 'Remplacer la capture (facultatif)' : 'Capture d\'écran (facultatif)' }}</label>
              <input :id="id(m, 'capture')" type="file" accept="image/png,image/jpeg,image/webp" @change="choisirCapture(m, $event)">
            </div>
          </template>
        </template>
      </fieldset>
      <p class="aide">Recopiez les compteurs affichés par chaque réseau. Laissez vide ce que vous ne voyez pas. N'écrivez rien sur la santé de quiconque.</p>
      <div class="boutons">
        <button type="submit" class="bouton" :disabled="envoi || !nombre">
          {{ envoi ? 'Envoi…' : nombre ? `Envoyer (${nombre})` : 'Rien de nouveau à envoyer' }}
        </button>
        <button type="button" class="bouton bouton-discret" :disabled="envoi" @click="ouvert = false">Fermer</button>
      </div>
    </form>
  </section>
</template>

<style scoped>
.soir { margin: 12px 0 18px; border-left: 4px solid var(--primaire); }
.soir h3 { margin-top: 0; }
.publication { border: 0; border-top: 1px solid var(--bordure); margin: 0; padding: 10px 0; }
.publication legend { font-weight: 700; padding: 0; }
.publication legend .aide { display: block; font-weight: 400; }
.compteurs { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 180px), 1fr)); gap: 0 12px; }
</style>
