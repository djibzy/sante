<script setup lang="ts">
import type { Campagne, Contenu, PageReleves, Plan, Releve, TableauDigital } from '~/types/campagnes'

// Tout ce qui attend la main de la direction, sur une seule liste et en mots simples : les textes
// à valider (un clic chacun) et les relevés du soir (un par un, ou tous d'un coup). Les pages
// « Contenus » et « Relevés » gardent le détail (versions, captures, motifs de refus).
const props = defineProps<{ campagne: Campagne; reference: string }>()
const emit = defineEmits<{ change: []; compte: [n: number] }>()
const { appeler } = useApiCampagnes()
const { referentiel, chargerReferentiel } = useReferentiel()
const { a } = useMoi()

const contenus = ref<Contenu[]>([])
// Les missions envoyées par une direction qui attend l'accord du propriétaire.
const missions = ref<Plan[]>([])
const releves = ref<Releve[]>([])
const plusDeReleves = ref(false)
const charge = ref(false)
const erreur = ref('')
const message = ref('')
const envoi = ref(false)
const medecin = reactive<Record<string, { relu: boolean; nom: string }>>({})

async function charger() {
  try {
    const digital = props.campagne.mode !== 'physique'
    const [c, r, t] = await Promise.all([
      appeler<Contenu[]>(`/api/v1/campagnes/${props.reference}/contenus`),
      digital
        ? appeler<PageReleves>(`/api/v1/campagnes/${props.reference}/digital/releves`, { query: { statut: 'soumis' } })
        : Promise.resolve({ releves: [], suivant: null } as PageReleves),
      digital ? appeler<TableauDigital>(`/api/v1/campagnes/${props.reference}/digital`) : Promise.resolve(null),
      chargerReferentiel(),
    ])
    missions.value = (t?.plans ?? []).filter(p => p.statut === 'a_valider')
    // Le texte d'une mission à valider se valide avec elle : il n'est pas listé deux fois.
    const dansUneMission = new Set(missions.value.flatMap(p => p.offres.map(o => o.contenu_id)))
    // Un texte écrit et pas encore validé, le plus proche de sa date de publication d'abord.
    contenus.value = c.filter(x => !x.approuve && x.texte_publication && !dansUneMission.has(x.id))
      .sort((a, b) => (a.prevu_le ?? '9999').localeCompare(b.prevu_le ?? '9999'))
    for (const x of contenus.value) medecin[x.id] ??= { relu: false, nom: x.relecteur }
    releves.value = r.releves.filter(x => !x.mission_annulee)
    plusDeReleves.value = !!r.suivant
    charge.value = true
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

const medecinExige = computed(() => props.campagne.relecture_clinique_requise)
const peutValider = (c: Contenu) => !medecinExige.value || (medecin[c.id]?.relu && !!medecin[c.id]?.nom.trim())

async function valider(c: Contenu) {
  erreur.value = message.value = ''
  envoi.value = true
  try {
    await appeler(`/api/v1/contenus/${c.id}/validation`, {
      method: 'POST',
      body: {
        valide_direction: true,
        valide_medical: medecinExige.value ? !!medecin[c.id]?.relu : false,
        relecteur: medecinExige.value ? medecin[c.id]?.nom.trim() ?? '' : '',
        reference: c.reference || `Validation du ${jourLong(aujourdHui())}`,
        revision_attendue: c.revision,
      },
    })
    message.value = `« ${c.titre} » est validé : les bénévoles pourront le recevoir.`
    emit('change')
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    envoi.value = false
    await charger()
  }
}

const libelleMesure = (cle: string) => referentiel.value?.mesures[cle] ?? cle
const resume = (r: Releve) => Object.entries(r.mesures)
  .filter(([, v]) => v !== null)
  .map(([cle, v]) => `${lireComptage(v)} ${libelleMesure(cle).replace(' (nombre)', '').toLowerCase()}`)
  .join(', ') || 'aucun chiffre'

async function confirmer(liste: Releve[]) {
  erreur.value = message.value = ''
  envoi.value = true
  let faits = 0
  try {
    for (const r of liste) {
      await appeler(`/api/v1/releves-digitaux/${r.id}/revue`, {
        method: 'POST',
        body: { decision: 'relu', motif: 'declaration_confirmee', revision_attendue: r.revision },
      })
      faits++
    }
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    if (faits) message.value = faits > 1 ? `${faits} relevés confirmés : ils comptent dans les résultats.` : 'Relevé confirmé : il compte dans les résultats.'
    envoi.value = false
    emit('change')
    await charger()
  }
}

async function accorder(p: Plan, accepte: boolean) {
  erreur.value = message.value = ''
  envoi.value = true
  try {
    await appeler(`/api/v1/plans-digitaux/${p.id}/accord`, { method: 'POST', body: { accepte, revision_attendue: p.revision } })
    message.value = accepte ? 'Mission publiée : les bénévoles peuvent la prendre.' : 'Mission renvoyée en brouillon à son auteur.'
    emit('change')
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    envoi.value = false
    await charger()
  }
}

// Rien à valider : la carte ne s'affiche pas. Deux textes et cinq relevés d'abord ; le reste sur demande.
const nombreAValider = computed(() => props.campagne.ouverte ? missions.value.length + contenus.value.length + releves.value.length : 0)
watch(nombreAValider, n => emit('compte', n))
const tousLesTextes = ref(false)
const tousLesReleves = ref(false)
const textesVus = computed(() => tousLesTextes.value ? contenus.value : contenus.value.slice(0, 2))
const relevesVus = computed(() => tousLesReleves.value ? releves.value : releves.value.slice(0, 5))

onMounted(charger)
</script>

<template>
  <div v-if="nombreAValider || erreur || message" class="carte fiche a-valider">
    <h2>À valider</h2>
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>

    <section v-if="missions.length && campagne.ouverte">
      <h3>Missions à publier ({{ missions.length }})</h3>
      <p class="aide">Envoyées par la direction. Elles s'ouvrent aux bénévoles avec votre accord, et leur texte est validé du même geste.</p>
      <ul class="liste">
        <li v-for="p in missions" :key="p.id" class="ligne-texte">
          <div class="tete">
            <strong>{{ p.offres[0]?.contenu_titre }}</strong>
            <span class="aide">{{ p.fin ? `du ${jourLong(p.jour)} au ${jourLong(p.fin)}` : jourLong(p.jour) }} · {{ p.offres.map(o => o.nom_reseau).join(', ') }}</span>
          </div>
          <blockquote v-if="p.offres[0]?.texte_publication">{{ p.offres[0]?.texte_publication }}</blockquote>
          <div v-if="a('proprietaire')" class="boutons">
            <button type="button" class="bouton bouton-petit" :disabled="envoi" @click="accorder(p, true)">Publier</button>
            <button type="button" class="bouton bouton-discret" :disabled="envoi" @click="accorder(p, false)">Renvoyer</button>
          </div>
          <p v-else class="aide">En attente de l'accord du propriétaire.</p>
        </li>
      </ul>
    </section>

    <section v-if="contenus.length && campagne.ouverte">
      <h3>Textes à valider ({{ contenus.length }})</h3>
      <p class="aide">Un bénévole ne reçoit un texte qu'une fois que vous avez confirmé qu'il est juste. Lisez-le, puis validez.</p>
      <ul class="liste">
        <li v-for="c in textesVus" :key="c.id" class="ligne-texte">
          <div class="tete">
            <strong>{{ c.titre }}</strong>
            <span class="aide">{{ c.prevu_le ? `prévu le ${jourLong(c.prevu_le)}` : 'sans date' }}<template v-if="c.version > 1"> · version {{ c.version }}, corrigée depuis la dernière validation</template></span>
          </div>
          <blockquote>{{ c.texte_publication }}</blockquote>
          <div v-if="medecinExige && medecin[c.id]" class="medecin">
            <label class="case"><input v-model="medecin[c.id]!.relu" type="checkbox"><span>Un professionnel de santé l'a relu et approuvé</span></label>
            <input v-model="medecin[c.id]!.nom" :aria-label="`Nom du professionnel qui a relu « ${c.titre} »`" maxlength="120" placeholder="Son nom (Dr …)">
          </div>
          <div class="boutons">
            <button type="button" class="bouton bouton-petit" :disabled="envoi || !peutValider(c)" @click="valider(c)">Valider ce texte</button>
            <NuxtLink :to="adresseRubrique(reference, 'textes')" class="bouton bouton-discret">Corriger</NuxtLink>
          </div>
        </li>
      </ul>
      <button v-if="contenus.length > 2" type="button" class="bouton bouton-discret" :aria-expanded="tousLesTextes" @click="tousLesTextes = !tousLesTextes">{{ tousLesTextes ? 'Montrer moins' : `Voir les ${contenus.length - 2} autres textes` }}</button>
    </section>

    <section v-if="releves.length && campagne.ouverte">
      <h3>Chiffres déclarés par les bénévoles ({{ releves.length }}{{ plusDeReleves ? ' et plus' : '' }})</h3>
      <p class="aide">
        Le soir, chaque bénévole indique combien de vues et de partages sa publication a eus. Ce n'est qu'une déclaration :
        quand vous la confirmez, elle compte dans les résultats de la campagne. Si un chiffre vous paraît faux, ouvrez la publication pour comparer.
      </p>
      <div class="boutons">
        <button type="button" class="bouton" :disabled="envoi" @click="confirmer(releves)">Tout confirmer ({{ releves.length }})</button>
        <NuxtLink :to="adresseRubrique(reference, 'releves')" class="bouton bouton-discret">Voir le détail ou en écarter un</NuxtLink>
      </div>
      <ul class="liste">
        <li v-for="r in relevesVus" :key="r.id" class="ligne-releve">
          <span>
            <strong>{{ r.benevole }}</strong> · {{ r.nom_reseau }} · {{ resume(r) }}
            <a v-if="r.lien_publication" :href="r.lien_publication" target="_blank" rel="noopener noreferrer">voir</a>
          </span>
          <button type="button" class="bouton bouton-discret" :disabled="envoi" @click="confirmer([r])">Confirmer</button>
        </li>
      </ul>
      <button v-if="releves.length > 5" type="button" class="bouton bouton-discret" :aria-expanded="tousLesReleves" @click="tousLesReleves = !tousLesReleves">{{ tousLesReleves ? 'Montrer moins' : `Voir les ${releves.length - 5} autres` }}</button>
    </section>
  </div>
</template>

<style scoped>
.a-valider h2 { margin: 0 0 6px; }
.a-valider section { border-top: 1px solid var(--bordure); padding-top: 10px; margin-top: 12px; }
.a-valider h3 { font-size: 1.05rem; margin: 0 0 4px; }
.liste { list-style: none; padding: 0; margin: 8px 0 0; display: grid; gap: 10px; }
.tete { display: flex; flex-wrap: wrap; gap: 4px 10px; align-items: baseline; }
blockquote { margin: 6px 0; padding: 8px 12px; border-left: 3px solid var(--primaire); background: var(--fond-doux); border-radius: 0 8px 8px 0; white-space: pre-line; }
.medecin { display: flex; flex-wrap: wrap; gap: 6px 14px; align-items: center; margin-bottom: 6px; }
.medecin input[type='text'], .medecin input:not([type]) { min-height: 36px; max-width: 260px; }
.case { display: inline-flex; gap: 6px; align-items: center; }
.ligne-releve { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 4px 10px; padding: 6px 0; border-bottom: 1px dashed var(--bordure); }
</style>
