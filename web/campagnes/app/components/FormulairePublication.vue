<script setup lang="ts">
import type { ContenuValide, Plan } from '~/types/campagnes'

// « Publier ou programmer » en quatre gestes, comme on met une vidéo en ligne : ajouter le texte
// (et son visuel), choisir les réseaux, publier maintenant ou programmer un jour et une heure,
// avec si l'on veut plusieurs jours d'ouverture. L'API décide si elle s'ouvre tout de suite (le propriétaire, une direction
// qui publie seule) ou si elle attend l'accord du propriétaire (« à valider » : une direction
// dont l'organisation le demande, un partenaire qui publie sur sa chaîne).
const props = defineProps<{
  reference: string
  debut: string | null
  fin: string | null
  relecture: boolean
  // Les textes déjà validés, que la coordination peut reprendre ; vide pour un partenaire.
  textes?: ContenuValide[]
  // Les réseaux cochés d'avance (« reseau|format »), ceux de la dernière mission.
  reseauxParDefaut?: string[]
}>()
const emit = defineEmits<{ publiee: [plan: Plan] }>()
const { appeler } = useApiCampagnes()
const { referentiel, chargerReferentiel } = useReferentiel()

const erreur = ref('')
const envoi = ref(false)
const publiee = ref<Plan | null>(null)
const champFichier = ref<HTMLInputElement | null>(null)

// Comme une vidéo en ligne : publier tout de suite, ou programmer une date et une heure.
// Une mission peut en plus rester ouverte plusieurs jours.
type Quand = 'maintenant' | 'programmer'
const commenceApres = () => !!props.debut && props.debut > aujourdHui()
// Programmer propose la prochaine ouverture : aujourd'hui tant que l'heure d'ouverture n'est pas
// passée, sinon demain (si la campagne dure encore).
function prochaineOuverture(): string {
  if (commenceApres()) return props.debut!
  const demain = lendemain(aujourdHui())
  const passee = maintenantLocal().slice(11, 16) >= HEURE_OUVERTURE
  return passee && (!props.fin || demain <= props.fin) ? demain : aujourdHui()
}
const VIDE = () => ({
  source: 'nouveau' as 'nouveau' | 'existant',
  contenu: '', // identifiant d'un texte déjà validé
  titre: '', texte: '', motsCles: '', consignes: '',
  reseaux: [...(props.reseauxParDefaut ?? [])],
  quand: (commenceApres() ? 'programmer' : 'maintenant') as Quand,
  jour: prochaineOuverture(), heure: HEURE_OUVERTURE,
  plusieursJours: false, fin: '',
  // Vide : la règle par défaut (le lendemain du dernier jour, à 10 h).
  rapports: '', heureRapports: HEURE_FIN_RAPPORTS,
  relu: false, relecteur: '',
  atteste: false,
})
const fiche = reactive(VIDE())
watch(() => props.reseauxParDefaut, (r) => {
  if (r?.length && !fiche.reseaux.length) fiche.reseaux = [...r]
})
onMounted(() => chargerReferentiel().catch(e => (erreur.value = messageApi(e))))

const textes = computed<ContenuValide[]>(() => props.textes ?? [])
const texteChoisi = computed(() => textes.value.find(c => c.id === fiche.contenu) ?? null)
const choixReseaux = computed(() => (referentiel.value?.reseaux ?? []).flatMap(r =>
  Object.keys(r.formats).map(f => ({ valeur: `${r.cle}|${f}`, libelle: `${r.nom} · ${referentiel.value?.formats[f] ?? f}` }))))
// Un nouveau texte, ou un fichier ajouté à un texte validé (nouvelle version) : à relire.
const aFichier = ref(false)
const relectureExigee = computed(() => props.relecture && (fiche.source === 'nouveau' || aFichier.value))
const fichierChoisi = () => champFichier.value?.files?.[0] ?? null

const dates = computed(() => {
  const maintenant = fiche.quand === 'maintenant'
  const jour = maintenant ? aujourdHui() : fiche.jour
  return {
    jour,
    fin: fiche.plusieursJours && fiche.fin ? fiche.fin : null,
    // L'heure de Bamako est l'heure UTC.
    ouvre: maintenant ? null : `${jour}T${fiche.heure}:00Z`,
  }
})
const heurePassee = computed(() => !!dates.value.ouvre && new Date(dates.value.ouvre).getTime() <= Date.now())
const resume = computed(() => {
  const d = dates.value
  const quand = fiche.quand === 'maintenant' ? 'publiée tout de suite' : `programmée le ${jourLong(d.jour)} à ${fiche.heure}`
  const duree = d.fin ? `, ouverte jusqu'au ${jourLong(d.fin)}` : ''
  const n = fiche.reseaux.length
  return `${n} réseau${n > 1 ? 'x' : ''}, ${quand}${duree}.`
})
// Ce que la mission fera sans autre réglage, dit avant l'envoi : jusqu'à quand les bénévoles la
// prennent, et jusqu'à quand ils envoient leurs preuves.
const horaires = computed(() => {
  const d = dates.value
  const preuves = fiche.rapports
    ? `${jourLong(fiche.rapports)} à ${heureCourte(fiche.heureRapports || HEURE_FIN_RAPPORTS)}`
    : `${jourLong(lendemain(d.fin ?? d.jour))} à ${heureCourte(HEURE_FIN_RAPPORTS)}`
  return `Les bénévoles la prennent jusqu'à ${heureCourte(HEURE_FERMETURE)}${d.fin ? `, le ${jourLong(d.fin)}` : ''} ; leurs preuves sont acceptées jusqu'au ${preuves}.`
})
const libelleEnvoi = computed(() => fiche.quand === 'maintenant' ? 'Publier maintenant' : 'Programmer')

async function publier(brouillon = false) {
  erreur.value = ''
  const fichier = fichierChoisi()
  if (fichier && !fiche.atteste) {
    erreur.value = 'Cochez l\'attestation avant de joindre le fichier.'
    return
  }
  if (!brouillon && heurePassee.value) {
    erreur.value = 'Cette heure est déjà passée : choisissez une heure à venir, ou « Publier maintenant ».'
    return
  }
  envoi.value = true
  try {
    // Le visuel, la vidéo ou le son d'abord : la mission le remet aux bénévoles avec le texte.
    const fichiers: string[] = []
    if (fichier) {
      const corps = new FormData()
      corps.append('fichier', fichier)
      corps.append('categorie', 'support')
      corps.append('pour_benevoles', 'true')
      corps.append('detecter', 'true')
      corps.append('atteste', 'true')
      const depose = await appeler<{ id: string }>(`/api/v1/campagnes/${props.reference}/fichiers`, { method: 'POST', body: corps })
      fichiers.push(depose.id)
    }
    const d = dates.value
    const plan = await appeler<Plan>(`/api/v1/campagnes/${props.reference}/missions`, {
      method: 'POST',
      body: {
        ...(fiche.source === 'existant'
          ? { contenu_id: fiche.contenu, titre: texteChoisi.value?.titre ?? fiche.titre }
          : { titre: fiche.titre, texte_publication: fiche.texte, mots_cles: fiche.motsCles }),
        consignes: fiche.consignes,
        reseaux: fiche.reseaux.map((v) => {
          const [reseau, format] = v.split('|')
          return { reseau, format }
        }),
        jour: d.jour,
        fin: d.fin,
        ouvre_le: d.ouvre,
        // L'heure de Bamako est l'heure UTC.
        rapports_jusquau: fiche.rapports ? `${fiche.rapports}T${fiche.heureRapports || HEURE_FIN_RAPPORTS}:00Z` : null,
        relu_par_professionnel: relectureExigee.value ? fiche.relu : false,
        relecteur: relectureExigee.value ? fiche.relecteur.trim() : '',
        fichiers,
        brouillon,
      },
    })
    publiee.value = plan
    Object.assign(fiche, { ...VIDE(), reseaux: fiche.reseaux })
    if (champFichier.value) champFichier.value.value = ''
    aFichier.value = false
    emit('publiee', plan)
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    envoi.value = false
  }
}

const message = computed(() => {
  const p = publiee.value
  if (!p) return ''
  if (p.statut === 'a_valider') return 'Mission envoyée pour validation : elle s\'ouvrira aux bénévoles après l\'accord du propriétaire.'
  if (p.statut === 'brouillon') return 'Brouillon enregistré : retrouvez-le dans « Publications ».'
  if (p.etat === 'programme') return 'Mission programmée : les bénévoles la verront à l\'heure choisie.'
  return 'Mission publiée : les bénévoles peuvent la prendre dès maintenant.'
})

</script>

<template>
  <div class="publication">
  <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>
  <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
  <form v-if="referentiel" class="etapes" @submit.prevent="publier(false)">
    <fieldset class="carte etape">
      <legend><span class="numero">1</span> Ajouter</legend>
      <div v-if="textes.length" class="choix-source" role="radiogroup" aria-label="Le texte">
        <label class="case"><input v-model="fiche.source" type="radio" value="nouveau"> Un nouveau texte</label>
        <label class="case"><input v-model="fiche.source" type="radio" value="existant"> Un texte déjà validé</label>
      </div>
      <template v-if="fiche.source === 'existant'">
        <div class="champ">
          <label for="pub-contenu">Texte</label>
          <select id="pub-contenu" v-model="fiche.contenu" required>
            <option value="" disabled>Choisir…</option>
            <option v-for="c in textes" :key="c.id" :value="c.id">{{ c.titre }}</option>
          </select>
        </div>
        <blockquote v-if="texteChoisi">{{ texteChoisi.texte }}</blockquote>
      </template>
      <template v-else>
        <div class="champ">
          <label for="pub-titre">Titre</label>
          <input id="pub-titre" v-model="fiche.titre" type="text" minlength="2" maxlength="200" required placeholder="Où se faire dépister">
        </div>
        <div class="champ">
          <label for="pub-texte">Texte à publier</label>
          <textarea id="pub-texte" v-model="fiche.texte" rows="4" maxlength="200" required aria-describedby="pub-texte-aide" />
          <span id="pub-texte-aide" class="aide">{{ fiche.texte.length }}/200. Le texte que les bénévoles copieront tel quel.</span>
        </div>
        <div class="champ">
          <label for="pub-mots">Mots-dièse (facultatif)</label>
          <input id="pub-mots" v-model="fiche.motsCles" type="text" maxlength="200" placeholder="#ParlonsVIH #Bamako">
        </div>
      </template>
      <div class="champ">
        <label for="pub-fichier">Visuel, vidéo ou son (facultatif)</label>
        <input id="pub-fichier" ref="champFichier" type="file" @change="aFichier = !!champFichier?.files?.length" accept="image/png,image/jpeg,image/webp,video/mp4,audio/mpeg,audio/mp4,audio/ogg,application/pdf">
      </div>
      <label class="case">
        <input v-model="fiche.atteste" type="checkbox">
        <span>J'atteste que ce fichier ne contient ni donnée personnelle (liste de noms, feuille de présence, photo d'une personne sans son accord écrit) ni information de santé sur une personne.</span>
      </label>
    </fieldset>

    <fieldset class="carte etape">
      <legend><span class="numero">2</span> Décrire</legend>
      <p class="aide">Les réseaux où les bénévoles publient (ceux de la dernière mission sont cochés).</p>
      <div class="reseaux">
        <label v-for="r in choixReseaux" :key="r.valeur" class="case">
          <input v-model="fiche.reseaux" type="checkbox" :value="r.valeur"> {{ r.libelle }}
        </label>
      </div>
      <div class="champ">
        <label for="pub-consignes">Consignes (facultatif)</label>
        <input id="pub-consignes" v-model="fiche.consignes" type="text" maxlength="200" placeholder="Publiez le visuel avec le texte, sans le modifier.">
      </div>
    </fieldset>

    <fieldset class="carte etape">
      <legend><span class="numero">3</span> Quand</legend>
      <div class="quand" role="radiogroup" aria-label="Quand">
        <label class="option" :class="{ choisie: fiche.quand === 'maintenant' }">
          <input v-model="fiche.quand" type="radio" value="maintenant" :disabled="commenceApres()">
          <span><strong>Publier maintenant</strong><span class="aide">Les bénévoles la voient tout de suite, jusqu'à {{ heureCourte(HEURE_FERMETURE) }}.</span></span>
        </label>
        <label class="option" :class="{ choisie: fiche.quand === 'programmer' }">
          <input v-model="fiche.quand" type="radio" value="programmer">
          <span><strong>Programmer</strong><span class="aide">Elle s'ouvre seule au jour et à l'heure choisis ({{ heureCourte(HEURE_OUVERTURE) }} d'habitude).</span></span>
        </label>
      </div>
      <div v-if="fiche.quand === 'programmer'" class="grille-champs">
        <div class="champ">
          <label for="pub-jour">Le</label>
          <ChampDate id="pub-jour" v-model="fiche.jour" required :min="debut && debut > aujourdHui() ? debut : aujourdHui()" :max="fin ?? undefined" />
        </div>
        <div class="champ">
          <label for="pub-heure">À (heure de Bamako)</label>
          <input id="pub-heure" v-model="fiche.heure" type="time" required>
        </div>
      </div>
      <label class="case">
        <input v-model="fiche.plusieursJours" type="checkbox">
        <span>Laisser la mission ouverte plusieurs jours</span>
      </label>
      <div v-if="fiche.plusieursJours" class="champ">
        <label for="pub-fin">Ouverte jusqu'au</label>
        <ChampDate id="pub-fin" v-model="fiche.fin" required :min="dates.jour" :max="fin ?? undefined" />
      </div>
      <p class="aide">
        Sans autre réglage, la mission ne prend plus de choix à {{ heureCourte(HEURE_FERMETURE) }}{{ fiche.plusieursJours ? ', son dernier jour' : '' }},
        et les preuves des bénévoles sont acceptées jusqu'au lendemain à {{ heureCourte(HEURE_FIN_RAPPORTS) }}, juste avant l'ouverture de la mission suivante.
      </p>
      <details>
        <summary>Rapports des bénévoles : choisir une autre limite</summary>
        <div class="grille-champs">
          <div class="champ">
            <label for="pub-rapports">Preuves acceptées jusqu'au</label>
            <ChampDate id="pub-rapports" v-model="fiche.rapports" :min="dates.fin ?? dates.jour" aria-describedby="pub-rapports-aide" />
          </div>
          <div class="champ">
            <label for="pub-rapports-heure">Heure limite (heure de Bamako)</label>
            <input id="pub-rapports-heure" v-model="fiche.heureRapports" type="time" :required="!!fiche.rapports">
          </div>
        </div>
        <span id="pub-rapports-aide" class="aide">Date vide : le lendemain du dernier jour de la mission, à {{ heureCourte(HEURE_FIN_RAPPORTS) }}.</span>
      </details>
    </fieldset>

    <fieldset class="carte etape">
      <legend><span class="numero">4</span> Publier</legend>
      <template v-if="relectureExigee">
        <label class="case">
          <input v-model="fiche.relu" type="checkbox" required>
          <span>Ce texte a été relu par un professionnel de santé, comme la campagne l'exige.</span>
        </label>
        <div class="champ">
          <label for="pub-relecteur">Nom du professionnel</label>
          <input id="pub-relecteur" v-model="fiche.relecteur" type="text" maxlength="120" required>
        </div>
      </template>
      <p class="rappel">{{ resume }} {{ horaires }}</p>
      <div class="boutons">
        <button type="submit" class="bouton" :disabled="envoi || !fiche.reseaux.length">{{ libelleEnvoi }}</button>
        <button type="button" class="bouton bouton-discret" :disabled="envoi || !fiche.reseaux.length" @click="publier(true)">Enregistrer en brouillon</button>
      </div>
    </fieldset>
  </form>
  </div>
</template>

<style scoped>
.etapes { display: grid; gap: 14px; }
.etape { border: 0; margin: 0; }
.etape legend { display: flex; align-items: center; gap: 8px; font-weight: 700; font-size: 1.1rem; padding: 0; margin-bottom: 8px; }
.numero { display: inline-grid; place-items: center; width: 28px; height: 28px; border-radius: 50%; background: var(--primaire); color: #fff; font-size: 0.95rem; }
.choix-source { display: flex; flex-wrap: wrap; gap: 6px 18px; margin-bottom: 8px; }
.reseaux { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 210px), 1fr)); gap: 4px 12px; margin-bottom: 8px; }
blockquote { margin: 4px 0; padding: 8px 12px; border-left: 3px solid var(--primaire); background: var(--fond-doux); border-radius: 0 8px 8px 0; }
details { margin-top: 8px; }
.quand { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 220px), 1fr)); gap: 8px; margin-bottom: 10px; }
.option { display: flex; align-items: flex-start; gap: 10px; padding: 12px; border: 1.5px solid var(--bordure); border-radius: 12px; cursor: pointer; }
.option.choisie { border-color: var(--primaire); background: var(--fond-doux); }
.option input { margin-top: 4px; }
.option strong { display: block; }
.option .aide { display: block; margin: 2px 0 0; }
</style>
