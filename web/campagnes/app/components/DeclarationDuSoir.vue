<script setup lang="ts">
import type { Comptage, MissionDigitale, Releve } from '~/types/campagnes'

// Le soir : un chiffre par publication, les vues (décision D74). Toutes les publications dont les
// preuves sont ouvertes sont sur le même écran, envoyées d'un seul bouton. Les autres compteurs, le
// lien et une capture sont repliés : ils restent facultatifs. Les chiffres sont cumulatifs, donc
// repris du dernier relevé ; rien n'est envoyé pour une ligne qui n'a pas changé.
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

/** Les publications à compter : publiées, ou d'un jour passé (celles d'aujourd'hui que l'on n'a
 * pas encore publiées se disent sur la mission elle-même), tant que les preuves sont ouvertes. */
const aDeclarer = computed(() => props.missions.filter(m =>
  m.statut !== 'annulee' && m.rapports_ouverts && (m.releve ? m.jour <= aujourdHui() : m.jour < aujourdHui())))
/** Le chiffre demandé d'abord : les vues, ou à défaut le premier compteur du réseau. */
const principale = (m: MissionDigitale) => m.mesures.find(x => x.cle === 'vues') ?? m.mesures[0]
const autres = (m: MissionDigitale) => m.mesures.filter(x => x.cle !== principale(m)?.cle)
const manque = (m: MissionDigitale) => { const p = principale(m); return !m.releve || (!!p && (m.releve.mesures[p.cle] ?? null) === null) }
// Avant la fin de l'après-midi, une publication du jour n'a presque pas de vues : le formulaire
// attend le soir, sauf s'il reste un jour passé sans chiffre.
const SOIR = 17
const voulu = ref(false)
const ouvert = computed(() => voulu.value || aDeclarer.value.some(m => manque(m) && (m.jour < aujourdHui() || new Date().getUTCHours() >= SOIR)))
const nom = (m: MissionDigitale) =>
  aDeclarer.value.filter(x => x.nom_reseau === m.nom_reseau).length > 1 ? `${m.nom_reseau} · ${m.nom_format}` : m.nom_reseau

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
  if (faits) message.value = `${faits} publication${faits > 1 ? 's' : ''} comptée${faits > 1 ? 's' : ''}. C'est tout pour aujourd'hui, merci !`
  if (ratees.length) erreur.value = `Pas envoyé : ${ratees.join(' ; ')}`
  if (!ratees.length) voulu.value = false
  emit('envoye')
}
</script>

<template>
  <section v-if="aDeclarer.length" :id="`compteurs-${campagne}`" class="carte soir" :aria-labelledby="`titre-soir-${campagne}`">
    <h2 :id="`titre-soir-${campagne}`">Combien de vues ?</h2>
    <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <div v-if="!ouvert" class="plus-tard">
      <p class="aide">{{ aDeclarer.some(manque) ? 'Revenez ce soir : vous écrirez juste le nombre de vues.' : 'Vos vues sont envoyées. Vous pouvez les mettre à jour.' }}</p>
      <button type="button" class="bouton bouton-secondaire bouton-petit" @click="voulu = true">{{ aDeclarer.some(manque) ? 'Les écrire maintenant' : 'Mettre à jour' }}</button>
    </div>
    <form v-else @submit.prevent="envoyer">
      <fieldset v-for="m in aDeclarer" :key="m.id" class="publication">
        <legend class="visuellement-cache">{{ nom(m) }} : {{ m.titre }}</legend>
        <template v-if="lignes[m.id]">
          <p v-if="m.jour < aujourdHui() || !m.releve" class="aide">{{ m.titre }}, {{ jourLong(m.jour) }}</p>
          <label v-if="!m.releve" class="case">
            <input v-model="lignes[m.id]!.publie" type="checkbox"> Je l'ai publiée sur {{ m.nom_reseau }}
          </label>
          <template v-if="lignes[m.id]!.publie">
            <ChampComptage
              v-if="principale(m)" v-model="lignes[m.id]!.mesures[principale(m)!.cle]"
              :identifiant="id(m, principale(m)!.cle)" :libelle="`${nom(m)} : ${principale(m)!.libelle.toLowerCase()}`"
            />
            <details>
              <summary>Ajouter une capture ou d'autres chiffres</summary>
              <div class="compteurs">
                <ChampComptage
                  v-for="x in autres(m)" :key="x.cle" v-model="lignes[m.id]!.mesures[x.cle]"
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
                <span class="aide">Cachez si possible les noms et commentaires des autres personnes.</span>
              </div>
            </details>
          </template>
        </template>
      </fieldset>
      <p class="aide">Recopiez le chiffre affiché par l'appli. Laissez vide si vous ne le voyez pas.</p>
      <div class="boutons">
        <button type="submit" class="bouton bouton-large" :disabled="envoi || !nombre">
          {{ envoi ? 'Envoi…' : 'Envoyer' }}
        </button>
        <button v-if="voulu" type="button" class="bouton bouton-discret" :disabled="envoi" @click="voulu = false">Fermer</button>
      </div>
    </form>
  </section>
</template>

<style scoped>
.soir { display: grid; gap: 10px; padding: 16px; margin: 14px 0; }
.soir h2 { margin: 0; font-size: 1.25rem; }
.plus-tard { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px; }
.plus-tard p { margin: 0; flex: 1 1 200px; }
.publication { border: 0; margin: 0; padding: 0 0 10px; min-width: 0; }
.publication > p { margin: 0 0 4px; }
summary { min-height: 44px; display: flex; align-items: center; font-weight: 650; color: var(--primaire-fonce); cursor: pointer; text-decoration: underline; text-underline-offset: 3px; }
.compteurs { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 180px), 1fr)); gap: 0 12px; }
</style>
