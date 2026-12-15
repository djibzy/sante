<script setup lang="ts">
import type { ContenuValide, Plan, TableauDigital } from '~/types/campagnes'

// « Publier une mission » en quatre gestes, comme on met une vidéo en ligne : ajouter le texte
// (et son visuel), choisir les réseaux, dire quand, publier. Une mission du jour, programmée ou
// de longue durée. Le propriétaire publie tout de suite ; une direction dont l'organisation
// demande l'accord du propriétaire envoie la mission « à valider » (l'API décide).
const { reference, campagne, chargerCampagne, erreurCampagne } = useCampagne()
useSeoMeta({ title: 'Publier une mission', robots: 'noindex' })
const { appeler } = useApiCampagnes()
const { quandPret } = useMoi()
const { referentiel, chargerReferentiel } = useReferentiel()

const tableau = ref<TableauDigital | null>(null)
const erreur = ref('')
const envoi = ref(false)
const publiee = ref<Plan | null>(null)
const champFichier = ref<HTMLInputElement | null>(null)
const fichierNote = ref('')

type Quand = 'aujourdhui' | 'programmer' | 'longue'
const VIDE = () => ({
  source: 'nouveau' as 'nouveau' | 'existant',
  contenu: '', // identifiant d'un texte déjà validé
  titre: '', texte: '', motsCles: '', consignes: '',
  reseaux: [] as string[], // « reseau|format »
  quand: 'aujourdhui' as Quand,
  jour: aujourdHui(), heure: '08:00', fin: '',
  rapports: '',
  relu: false, relecteur: '',
  atteste: false,
})
const fiche = reactive(VIDE())

async function charger() {
  try {
    const [t] = await Promise.all([
      appeler<TableauDigital>(`/api/v1/campagnes/${reference.value}/digital`),
      chargerReferentiel(),
    ])
    tableau.value = t
    // Les réseaux de la dernière mission, cochés d'avance.
    const derniere = [...t.plans].reverse().find(p => p.statut !== 'brouillon')
    if (derniere && !fiche.reseaux.length) fiche.reseaux = derniere.offres.map(o => `${o.reseau}|${o.format}`)
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

const textes = computed<ContenuValide[]>(() => tableau.value?.contenus_valides ?? [])
const texteChoisi = computed(() => textes.value.find(c => c.id === fiche.contenu) ?? null)
const choixReseaux = computed(() => (referentiel.value?.reseaux ?? []).flatMap(r =>
  Object.keys(r.formats).map(f => ({ valeur: `${r.cle}|${f}`, libelle: `${r.nom} · ${referentiel.value?.formats[f] ?? f}` }))))
const relectureExigee = computed(() => !!campagne.value?.relecture_clinique_requise && fiche.source === 'nouveau')
const fichierChoisi = () => champFichier.value?.files?.[0] ?? null

const dates = computed(() => {
  if (fiche.quand === 'aujourdhui') return { jour: aujourdHui(), fin: null, ouvre: null }
  if (fiche.quand === 'programmer') return { jour: fiche.jour, fin: null, ouvre: `${fiche.jour}T${fiche.heure}:00Z` }
  return { jour: fiche.jour, fin: fiche.fin || null, ouvre: null }
})
const resume = computed(() => {
  const d = dates.value
  const quand = fiche.quand === 'aujourdhui' ? 'aujourd\'hui'
    : fiche.quand === 'programmer' ? `le ${jourLong(d.jour)} à ${fiche.heure}`
      : `du ${jourLong(d.jour)} au ${jourLong(d.fin)}`
  const n = fiche.reseaux.length
  return `${n} réseau${n > 1 ? 'x' : ''}, ${quand}.`
})

async function publier(brouillon = false) {
  erreur.value = fichierNote.value = ''
  const fichier = fichierChoisi()
  if (fichier && !fiche.atteste) {
    erreur.value = 'Cochez l\'attestation avant de joindre le fichier.'
    return
  }
  envoi.value = true
  try {
    const d = dates.value
    const plan = await appeler<Plan>(`/api/v1/campagnes/${reference.value}/missions`, {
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
        rapports_jusquau: fiche.rapports ? `${fiche.rapports}T23:59:00Z` : null,
        relu_par_professionnel: relectureExigee.value ? fiche.relu : false,
        relecteur: relectureExigee.value ? fiche.relecteur.trim() : '',
        brouillon,
      },
    })
    // Le visuel, la vidéo ou le son : rattaché au texte, remis aux bénévoles avec la mission.
    const contenuId = plan.offres[0]?.contenu_id
    if (fichier && contenuId) {
      const corps = new FormData()
      corps.append('fichier', fichier)
      corps.append('categorie', 'support')
      corps.append('contenu_id', contenuId)
      corps.append('pour_benevoles', 'true')
      corps.append('detecter', 'true')
      corps.append('atteste', 'true')
      try {
        await appeler(`/api/v1/campagnes/${reference.value}/fichiers`, { method: 'POST', body: corps })
      } catch (e) {
        fichierNote.value = `La mission est publiée, mais le fichier n'est pas passé : ${messageApi(e)} Déposez-le dans « Fichiers ».`
      }
    }
    publiee.value = plan
    Object.assign(fiche, { ...VIDE(), reseaux: fiche.reseaux })
    if (champFichier.value) champFichier.value.value = ''
    await charger()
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

quandPret(() => Promise.all([chargerCampagne(), charger()]), PILOTAGE)
</script>

<template>
  <section class="conteneur">
    <AccesRole :roles="PILOTAGE">
      <EnteteCampagne :campagne="campagne" :reference="reference" :erreur="erreurCampagne" />
      <h2>Publier une mission</h2>
      <p class="aide">Quatre gestes : le texte, les réseaux, quand, puis publier. Pour une mission du jour, programmée ou de longue durée.</p>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>
      <div v-if="fichierNote" class="alerte alerte-info" role="note">{{ fichierNote }}</div>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <p v-if="campagne && !campagne.ouverte" class="alerte alerte-info" role="note">Cette campagne est clôturée : plus de nouvelle mission.</p>

      <form v-else-if="campagne && referentiel" class="etapes" @submit.prevent="publier(false)">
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
            <input id="pub-fichier" ref="champFichier" type="file" accept="image/png,image/jpeg,image/webp,video/mp4,audio/mpeg,audio/mp4,audio/ogg,application/pdf">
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
          <div class="choix-source" role="radiogroup" aria-label="Quand">
            <label class="case"><input v-model="fiche.quand" type="radio" value="aujourdhui"> Aujourd'hui</label>
            <label class="case"><input v-model="fiche.quand" type="radio" value="programmer"> Programmer</label>
            <label class="case"><input v-model="fiche.quand" type="radio" value="longue"> Longue durée</label>
          </div>
          <div v-if="fiche.quand !== 'aujourdhui'" class="grille-champs">
            <div class="champ">
              <label for="pub-jour">{{ fiche.quand === 'longue' ? 'Du' : 'Le' }}</label>
              <ChampDate id="pub-jour" v-model="fiche.jour" required :min="campagne.debut_le ?? undefined" :max="campagne.fin_le ?? undefined" />
            </div>
            <div v-if="fiche.quand === 'programmer'" class="champ">
              <label for="pub-heure">À (heure de Bamako)</label>
              <input id="pub-heure" v-model="fiche.heure" type="time" required>
            </div>
            <div v-else class="champ">
              <label for="pub-fin">Au</label>
              <ChampDate id="pub-fin" v-model="fiche.fin" required :min="fiche.jour" :max="campagne.fin_le ?? undefined" />
            </div>
          </div>
          <details>
            <summary>Rapports des bénévoles</summary>
            <div class="champ">
              <label for="pub-rapports">Preuves acceptées jusqu'au</label>
              <ChampDate id="pub-rapports" v-model="fiche.rapports" :min="dates.fin ?? dates.jour" />
              <span class="aide">Vide : trois jours après le dernier jour de la mission.</span>
            </div>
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
          <p class="rappel">{{ resume }}</p>
          <div class="boutons">
            <button type="submit" class="bouton" :disabled="envoi || !fiche.reseaux.length">Publier la mission</button>
            <button type="button" class="bouton bouton-discret" :disabled="envoi || !fiche.reseaux.length" @click="publier(true)">Enregistrer en brouillon</button>
          </div>
        </fieldset>
      </form>
      <p v-else-if="!erreur" class="aide" role="status">Chargement…</p>
    </AccesRole>
  </section>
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
</style>
