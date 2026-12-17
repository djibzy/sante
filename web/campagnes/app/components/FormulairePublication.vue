<script setup lang="ts">
import type { ContenuValide, Plan } from '~/types/campagnes'

// « Publier ou programmer » en quatre étapes, une à la fois, comme on met une vidéo en ligne :
// le contenu (texte et visuel), les réseaux, le moment (publier maintenant ou programmer un jour et
// une heure, plusieurs jours si l'on veut), puis la vérification avant l'envoi. On avance avec
// « Suivant » quand l'étape est complète, on revient à une étape faite en touchant son nom. L'API décide si elle s'ouvre tout de suite (le propriétaire, une direction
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
const VIDE = () => ({
  source: 'nouveau' as 'nouveau' | 'existant',
  contenu: '', // identifiant d'un texte déjà validé
  titre: '', texte: '', motsCles: '', lienPage: '', consignes: '',
  reseaux: [...(props.reseauxParDefaut ?? [])],
  quand: (commenceApres() ? 'programmer' : 'maintenant') as Quand,
  jour: commenceApres() ? props.debut! : aujourdHui(), heure: HEURE_OUVERTURE,
  plusieursJours: false, fin: '',
  // Vide : la règle par défaut (le lendemain du dernier jour, à 10 h).
  rapports: '', heureRapports: HEURE_FIN_RAPPORTS,
  relu: false, relecteur: '',
  atteste: false,
})
const fiche = reactive(VIDE())
// « Programmer » choisi : si l'heure proposée (10 h, l'ouverture) est déjà passée aujourd'hui, on
// propose la prochaine ouverture, demain à 10 h, plutôt qu'une heure refusée. Le dernier jour de
// la campagne, il n'y a pas de lendemain : on propose la prochaine heure pleine, tant qu'elle
// vient avant la fermeture de 22 h.
watch(() => fiche.quand, (quand) => {
  if (quand !== 'programmer' || fiche.jour !== aujourdHui()) return
  const maintenant = new Date()
  if (new Date(`${fiche.jour}T${fiche.heure}:00Z`).getTime() > maintenant.getTime()) return
  const demain = lendemain(aujourdHui())
  const prochaine = maintenant.getUTCHours() + 1
  if (!props.fin || demain <= props.fin) {
    fiche.jour = demain
    fiche.heure = HEURE_OUVERTURE
  } else if (prochaine < Number(HEURE_FERMETURE.slice(0, 2))) {
    fiche.heure = `${String(prochaine).padStart(2, '0')}:00`
  }
})
watch(() => props.reseauxParDefaut, (r) => {
  if (r?.length && !fiche.reseaux.length) fiche.reseaux = [...r]
})
// Les quatre étapes ; on ne passe à la suivante que si celle-ci est complète.
const ETAPES = ['Contenu', 'Réseaux', 'Programmer', 'Vérifier et publier'] as const
const etape = ref(0)
const titreEtape = ref<HTMLElement | null>(null)
function aller(i: number) {
  erreur.value = ''
  etape.value = i
  // Le lecteur d'écran et le clavier suivent : le titre de l'étape prend le focus.
  nextTick(() => titreEtape.value?.focus())
}
/** Ce qui manque pour quitter l'étape `i`, ou rien. */
function manque(i: number): string {
  if (i === 0) {
    if (fiche.source === 'existant' && !fiche.contenu) return 'Choisissez le texte déjà validé.'
    if (fiche.source === 'nouveau' && fiche.titre.trim().length < 2) return 'Donnez un titre à la mission.'
    if (fiche.source === 'nouveau' && !fiche.texte.trim()) return 'Écrivez le texte que les bénévoles publieront.'
    if (aFichier.value && !fiche.atteste) return 'Cochez l\'attestation avant de joindre le fichier.'
  }
  if (i === 1 && !fiche.reseaux.length) return 'Choisissez au moins un réseau.'
  if (i === 2) {
    if (fiche.quand === 'programmer' && (!fiche.jour || !fiche.heure)) return 'Choisissez le jour et l\'heure.'
    if (heurePassee.value) return 'Cette heure est déjà passée : choisissez une heure à venir, ou « Publier maintenant ».'
    if (fiche.plusieursJours && !fiche.fin) return 'Choisissez jusqu\'à quel jour la mission reste ouverte.'
  }
  if (i === 3 && relectureExigee.value && (!fiche.relu || !fiche.relecteur.trim())) {
    return 'Confirmez la relecture par un professionnel de santé et donnez son nom.'
  }
  return ''
}
function suivant() {
  const m = manque(etape.value)
  if (m) {
    erreur.value = m
    return
  }
  aller(etape.value + 1)
}
const faite = (i: number) => i < etape.value
const nomsReseaux = computed(() => fiche.reseaux.map(v => choixReseaux.value.find(r => r.valeur === v)?.libelle ?? v))
const texteAffiche = computed(() => fiche.source === 'existant' ? (texteChoisi.value?.texte ?? '') : fiche.texte)
const titreAffiche = computed(() => fiche.source === 'existant' ? (texteChoisi.value?.titre ?? '') : fiche.titre)
const nomFichier = ref('')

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
  // Toutes les étapes sont relues avant l'envoi ; on ramène à la première qui manque.
  for (let i = 0; i < ETAPES.length; i++) {
    if (brouillon && i >= 2) break
    const m = manque(i)
    if (m) {
      aller(i)
      erreur.value = m
      return
    }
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
          : { titre: fiche.titre, texte_publication: fiche.texte, mots_cles: fiche.motsCles, lien: fiche.lienPage.trim() }),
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
    nomFichier.value = ''
    etape.value = 0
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
  <form v-if="referentiel" novalidate @submit.prevent="etape < ETAPES.length - 1 ? suivant() : publier(false)">
    <!-- Où l'on en est : les étapes faites se rouvrent d'un appui. -->
    <ol class="progression" aria-label="Étapes de la publication">
      <li v-for="(nom, i) in ETAPES" :key="nom" :class="{ courante: i === etape, faite: faite(i) }" :aria-current="i === etape ? 'step' : undefined">
        <button v-if="faite(i)" type="button" class="lien-etape" :aria-label="`Revenir à l'étape ${i + 1} : ${nom}`" @click="aller(i)">
          <span class="numero" aria-hidden="true">✓</span><span>{{ nom }}</span>
        </button>
        <span v-else class="lien-etape"><span class="numero">{{ i + 1 }}</span><span>{{ nom }}</span></span>
      </li>
    </ol>

    <div class="carte etape">
      <h3 ref="titreEtape" tabindex="-1" class="titre-etape">
        <span class="compteur">Étape {{ etape + 1 }} sur {{ ETAPES.length }}</span>
        {{ ETAPES[etape] }}
      </h3>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>

      <!-- 1. Contenu : gardé en page (v-show) pour ne pas perdre le fichier choisi. -->
      <div v-show="etape === 0">
        <div v-if="textes.length" class="choix-source" role="radiogroup" aria-label="Le texte">
          <label class="case"><input v-model="fiche.source" type="radio" value="nouveau"> Un nouveau texte</label>
          <label class="case"><input v-model="fiche.source" type="radio" value="existant"> Un texte déjà validé</label>
        </div>
        <template v-if="fiche.source === 'existant'">
          <div class="champ">
            <label for="pub-contenu">Texte</label>
            <select id="pub-contenu" v-model="fiche.contenu">
              <option value="" disabled>Choisir…</option>
              <option v-for="c in textes" :key="c.id" :value="c.id">{{ c.titre }}</option>
            </select>
            <span class="aide">Déjà validé : il repart sans nouvelle validation.</span>
          </div>
          <blockquote v-if="texteChoisi">{{ texteChoisi.texte }}</blockquote>
        </template>
        <template v-else>
          <div class="champ">
            <label for="pub-titre">Titre</label>
            <input id="pub-titre" v-model="fiche.titre" type="text" minlength="2" maxlength="200" placeholder="Où se faire dépister">
          </div>
          <div class="champ">
            <label for="pub-texte">Texte à publier</label>
            <textarea id="pub-texte" v-model="fiche.texte" rows="4" maxlength="200" aria-describedby="pub-texte-aide" />
            <span id="pub-texte-aide" class="aide">{{ fiche.texte.length }}/200. Le texte que les bénévoles copieront tel quel.</span>
          </div>
          <div class="champ">
            <label for="pub-mots">Mots-dièse (facultatif)</label>
            <input id="pub-mots" v-model="fiche.motsCles" type="text" maxlength="200" placeholder="#ParlonsVIH #Bamako">
          </div>
          <div class="champ">
            <label for="pub-lien">Lien de votre page, si vous avez déjà publié (facultatif)</label>
            <input id="pub-lien" v-model="fiche.lienPage" type="url" inputmode="url" maxlength="1500" placeholder="https://whatsapp.com/channel/…" aria-describedby="pub-lien-aide">
            <span id="pub-lien-aide" class="aide">Votre chaîne WhatsApp ou votre page Facebook : il s'ajoute à la légende des bénévoles, pour que ceux qui voient leur statut ou leur publication vous suivent.</span>
          </div>
        </template>
        <div class="champ">
          <label for="pub-fichier">Visuel, vidéo ou son (facultatif)</label>
          <input
            id="pub-fichier" ref="champFichier" type="file"
            accept="image/png,image/jpeg,image/webp,video/mp4,audio/mpeg,audio/mp4,audio/ogg,application/pdf"
            @change="aFichier = !!champFichier?.files?.length; nomFichier = champFichier?.files?.[0]?.name ?? ''"
          >
        </div>
        <label v-if="aFichier" class="case">
          <input v-model="fiche.atteste" type="checkbox">
          <span>J'atteste que ce fichier ne contient ni donnée personnelle (liste de noms, feuille de présence, photo d'une personne sans son accord écrit) ni information de santé sur une personne.</span>
        </label>
      </div>

      <!-- 2. Réseaux -->
      <div v-show="etape === 1">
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
      </div>

      <!-- 3. Programmer : avant de publier, on choisit le moment. -->
      <div v-show="etape === 2">
        <div class="quand" role="radiogroup" aria-label="Quand">
          <label class="option" :class="{ choisie: fiche.quand === 'maintenant' }">
            <input v-model="fiche.quand" type="radio" value="maintenant" :disabled="commenceApres()">
            <span><strong>Publier maintenant</strong><span class="aide">Les bénévoles la voient dès l'envoi, jusqu'à {{ heureCourte(HEURE_FERMETURE) }}.</span></span>
          </label>
          <label class="option" :class="{ choisie: fiche.quand === 'programmer' }">
            <input v-model="fiche.quand" type="radio" value="programmer">
            <span><strong>Programmer</strong><span class="aide">Elle s'ouvre seule au jour et à l'heure choisis ({{ heureCourte(HEURE_OUVERTURE) }} d'habitude).</span></span>
          </label>
        </div>
        <div v-if="fiche.quand === 'programmer'" class="grille-champs">
          <div class="champ">
            <label for="pub-jour">Le</label>
            <ChampDate id="pub-jour" v-model="fiche.jour" :min="debut && debut > aujourdHui() ? debut : aujourdHui()" :max="fin ?? undefined" />
          </div>
          <div class="champ">
            <label for="pub-heure">À (heure de Bamako)</label>
            <input id="pub-heure" v-model="fiche.heure" type="time">
          </div>
        </div>
        <label class="case">
          <input v-model="fiche.plusieursJours" type="checkbox">
          <span>Laisser la mission ouverte plusieurs jours</span>
        </label>
        <div v-if="fiche.plusieursJours" class="champ">
          <label for="pub-fin">Ouverte jusqu'au</label>
          <ChampDate id="pub-fin" v-model="fiche.fin" :min="dates.jour" :max="fin ?? undefined" />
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
              <input id="pub-rapports-heure" v-model="fiche.heureRapports" type="time">
            </div>
          </div>
          <span id="pub-rapports-aide" class="aide">Date vide : le lendemain du dernier jour de la mission, à {{ heureCourte(HEURE_FIN_RAPPORTS) }}.</span>
        </details>
      </div>

      <!-- 4. Vérifier et publier -->
      <div v-show="etape === 3">
        <dl class="recapitulatif">
          <div>
            <dt>Contenu <button type="button" class="bouton-lien" @click="aller(0)">Modifier</button></dt>
            <dd><strong>{{ titreAffiche }}</strong><br>{{ texteAffiche }}<template v-if="fiche.motsCles && fiche.source === 'nouveau'"><br>{{ fiche.motsCles }}</template><template v-if="fiche.lienPage.trim() && fiche.source === 'nouveau'"><br>👉 Suivez notre page : {{ fiche.lienPage.trim() }}</template></dd>
            <dd v-if="nomFichier" class="aide">Fichier joint : {{ nomFichier }}</dd>
          </div>
          <div>
            <dt>Réseaux <button type="button" class="bouton-lien" @click="aller(1)">Modifier</button></dt>
            <dd>{{ nomsReseaux.join(' · ') }}</dd>
            <dd v-if="fiche.consignes" class="aide">Consignes : {{ fiche.consignes }}</dd>
          </div>
          <div>
            <dt>Moment <button type="button" class="bouton-lien" @click="aller(2)">Modifier</button></dt>
            <dd>{{ resume }}</dd>
            <dd class="aide">{{ horaires }}</dd>
          </div>
        </dl>
        <template v-if="relectureExigee">
          <label class="case">
            <input v-model="fiche.relu" type="checkbox">
            <span>Ce texte a été relu par un professionnel de santé, comme la campagne l'exige.</span>
          </label>
          <div class="champ">
            <label for="pub-relecteur">Nom du professionnel</label>
            <input id="pub-relecteur" v-model="fiche.relecteur" type="text" maxlength="120">
          </div>
        </template>
      </div>

      <div class="boutons navigation">
        <button v-if="etape > 0" type="button" class="bouton bouton-discret" :disabled="envoi" @click="aller(etape - 1)">Retour</button>
        <button v-if="etape < ETAPES.length - 1" type="submit" class="bouton">Suivant</button>
        <template v-else>
          <button type="submit" class="bouton" :disabled="envoi">{{ libelleEnvoi }}</button>
          <button type="button" class="bouton bouton-discret" :disabled="envoi" @click="publier(true)">Enregistrer en brouillon</button>
        </template>
      </div>
    </div>
  </form>
  </div>
</template>

<style scoped>
.progression { display: grid; grid-template-columns: repeat(4, 1fr); gap: 6px; list-style: none; margin: 0 0 12px; padding: 0; counter-reset: none; }
.progression li { min-width: 0; border-top: 4px solid var(--bordure); padding-top: 6px; }
.progression li.faite { border-top-color: var(--primaire); }
.progression li.courante { border-top-color: var(--primaire); }
.lien-etape { display: flex; align-items: center; gap: 6px; padding: 0; border: 0; background: none; font: inherit; font-size: 0.9rem; color: var(--texte-doux, inherit); text-align: left; }
button.lien-etape { cursor: pointer; text-decoration: underline; text-underline-offset: 3px; }
.courante .lien-etape { color: var(--texte); font-weight: 700; }
.numero { flex: none; display: inline-grid; place-items: center; width: 26px; height: 26px; border-radius: 50%; background: var(--fond-doux); color: var(--texte); font-size: 0.85rem; font-weight: 700; }
.courante .numero, .faite .numero { background: var(--primaire); color: #fff; }
@media (max-width: 520px) { .progression li:not(.courante) .lien-etape span:last-child { display: none; } }
.titre-etape { display: grid; gap: 2px; margin: 0 0 12px; font-size: 1.2rem; }
.titre-etape:focus { outline: none; }
.compteur { font-size: 0.85rem; font-weight: 600; color: var(--texte-doux, inherit); }
.recapitulatif { display: grid; gap: 12px; margin: 0 0 12px; }
.recapitulatif dt { display: flex; justify-content: space-between; gap: 8px; font-weight: 700; }
.recapitulatif dd { margin: 2px 0 0; }
.bouton-lien { padding: 0; border: 0; background: none; color: var(--primaire); font: inherit; font-weight: 600; text-decoration: underline; cursor: pointer; }
.navigation { margin-top: 14px; }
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
