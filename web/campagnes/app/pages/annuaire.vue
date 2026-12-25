<script setup lang="ts">
import type { BilanImport, PageProfils, Profil } from '~/types/campagnes'

// L'annuaire de coordination : huit champs par bénévole, rien d'autre. Un seul compte, nommé par
// le propriétaire, ajoute et corrige les fiches ; les autres les lisent, dans leur périmètre.
useSeoMeta({ title: 'Bénévoles', robots: 'noindex' })
const { appeler } = useApiCampagnes()
const { moi, quandPret } = useMoi()
const profils = ref<Profil[]>([])
const page = ref<PageProfils | null>(null)
const filtre = reactive({ q: '', statut: '' })
const erreur = ref('')
const message = ref('')
const envoi = ref(false)
const edite = ref<string | null>(null) // id, « nouvelle » ou rien
const efface = ref(false)
// Importer une liste : collée depuis un tableur, ou lue dans un fichier CSV.
const importe = ref(false)
const liste = ref('')
const statutImport = ref<'approuvee' | 'en_attente'>('approuvee')
const bilanImport = ref<(BilanImport & { lues: number }) | null>(null)
const lues = computed(() => lireListe(liste.value))
const PAR_ENVOI = 500

const DISPONIBILITES = [
  { cle: 'matin', libelle: 'Matin' }, { cle: 'apres_midi', libelle: 'Après-midi' },
  { cle: 'soir', libelle: 'Soir' }, { cle: 'week_end', libelle: 'Week-end' },
  { cle: 'indisponible', libelle: 'Indisponible' },
]
const libelleDisponibilite = (cle: string) => DISPONIBILITES.find(d => d.cle === cle)?.libelle ?? cle
const VIDE = {
  prenom: '', nom: '', telephone: '', zone: '', equipe: '', role: '',
  disponibilites: [] as string[], statut_demande: 'approuvee',
}
const fiche = reactive({ ...VIDE })
const courante = computed(() => profils.value.find(p => p.id === edite.value) ?? null)

async function lister(suite = false) {
  try {
    const recue = await appeler<PageProfils>('/api/v1/profils', {
      query: {
        ...Object.fromEntries(Object.entries(filtre).filter(([, v]) => v)),
        ...(suite && page.value?.suivant ? { apres: page.value.suivant } : {}),
      },
    })
    profils.value = suite ? [...profils.value, ...recue.profils] : recue.profils
    page.value = recue
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

function editer(p: Profil | null) {
  erreur.value = message.value = ''
  efface.value = false
  edite.value = p?.id ?? 'nouvelle'
  Object.assign(fiche, p
    ? {
        prenom: p.prenom, nom: p.nom, telephone: p.telephone ? formaterTelephone(p.telephone) : '', zone: p.zone,
        equipe: p.equipe, role: p.role, disponibilites: [...p.disponibilites], statut_demande: p.statut_demande,
      }
    : { ...VIDE, disponibilites: [] })
}

/** « Indisponible » ne se combine avec aucun autre créneau. */
function cocher(cle: string) {
  const choisies = new Set(fiche.disponibilites)
  if (choisies.has(cle)) choisies.delete(cle)
  else if (cle === 'indisponible') choisies.clear(), choisies.add(cle)
  else choisies.delete('indisponible'), choisies.add(cle)
  fiche.disponibilites = DISPONIBILITES.map(d => d.cle).filter(d => choisies.has(d))
}

async function enregistrer() {
  erreur.value = message.value = ''
  envoi.value = true
  try {
    const enregistree = courante.value
      ? await appeler<Profil>(`/api/v1/profils/${courante.value.id}`, { method: 'PATCH', body: { ...fiche, revision_attendue: courante.value.revision } })
      : await appeler<Profil>('/api/v1/profils', { method: 'POST', body: { ...fiche } })
    message.value = `Fiche de ${enregistree.prenom} ${enregistree.nom} enregistrée.`
    edite.value = null
    await lister()
  } catch (e) {
    erreur.value = messageApi(e)
    if (estConflit(e)) {
      edite.value = null
      await lister()
    }
  } finally {
    envoi.value = false
  }
}

async function lireFichier(evenement: Event) {
  const fichier = (evenement.target as HTMLInputElement).files?.[0]
  if (fichier) liste.value = await fichier.text()
}

/** Les lignes valides entrent ; les autres sont rendues avec leur numéro et la raison. */
async function importer() {
  erreur.value = message.value = ''
  bilanImport.value = null
  envoi.value = true
  const lignes = lues.value.lignes
  const decalage = lues.value.entete ? 1 : 0 // la ligne d'en-tête compte dans les numéros affichés
  const total: BilanImport & { lues: number } = { creees: 0, doublons: [], erreurs: [], total: 0, lues: lignes.length }
  try {
    for (let debut = 0; debut < lignes.length; debut += PAR_ENVOI) {
      const recu = await appeler<BilanImport>('/api/v1/profils/import', {
        method: 'POST', body: { lignes: lignes.slice(debut, debut + PAR_ENVOI), statut_demande: statutImport.value },
      })
      total.creees += recu.creees
      total.total = recu.total
      total.doublons.push(...recu.doublons.map(n => n + debut + decalage))
      total.erreurs.push(...recu.erreurs.map(e => ({ ligne: e.ligne + debut + decalage, message: e.message })))
    }
    bilanImport.value = total
    message.value = `${total.creees} fiche${total.creees > 1 ? 's ajoutées' : ' ajoutée'} sur ${total.lues} ligne${total.lues > 1 ? 's' : ''}.`
    if (!total.erreurs.length) liste.value = ''
    await lister()
  } catch (e) {
    erreur.value = messageApi(e)
    bilanImport.value = total.creees ? total : null
    await lister()
  } finally {
    envoi.value = false
  }
}

/** À la demande de la personne. Sans mission la fiche disparaît ; avec des missions elle est
 * vidée (plus de nom ni de numéro), et ses missions passées restent comme des lignes sans nom. */
async function effacer(p: Profil) {
  if (!efface.value) {
    efface.value = true
    return
  }
  erreur.value = message.value = ''
  envoi.value = true
  try {
    await appeler(`/api/v1/profils/${p.id}`, { method: 'DELETE' })
    message.value = `Fiche de ${p.prenom} ${p.nom} effacée.`
    edite.value = null
    await lister()
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    envoi.value = false
    efface.value = false
  }
}

quandPret(() => lister(), COORDINATION, ['benevoles'])
</script>

<template>
  <section class="conteneur">
    <AccesRole :roles="COORDINATION" :espaces="['benevoles']">
      <RetourCampagne espace="benevoles" />
      <div class="entete-page">
        <h1>Bénévoles</h1>
        <div v-if="page?.editeur" class="boutons">
          <button v-if="edite !== 'nouvelle'" type="button" class="bouton" @click="editer(null)">Ajouter un bénévole</button>
          <button v-if="!importe" type="button" class="bouton bouton-secondaire" @click="importe = true; bilanImport = null">Importer une liste</button>
        </div>
      </div>
      <p class="rappel">
        <template v-if="page?.total !== null && page?.total !== undefined">{{ page.total }} fiche{{ page.total > 1 ? 's' : '' }} sur {{ nombre(page.plafond) }} au plus. </template>
        <template v-if="page?.editeur">Vous tenez l'annuaire : vous seul ajoutez et corrigez les fiches.</template>
        <template v-else-if="moi?.annuaire_sans_editeur">Personne ne tient encore l'annuaire : le propriétaire doit nommer son responsable (page d'accueil ou « Accès »).</template>
        <template v-else>Seul le responsable nommé de l'annuaire ajoute et corrige les fiches.</template>
      </p>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>

      <form v-if="importe" class="carte fiche" @submit.prevent="importer">
        <h2>Importer une liste</h2>
        <p class="rappel">
          Collez les lignes de votre tableur, ou choisissez un fichier CSV. Colonnes : prénom, nom, téléphone, zone, équipe,
          disponibilités, rôle. Une première ligne de titres est reconnue. Aucune information de santé.
        </p>
        <div class="champ">
          <label for="liste">Lignes à importer</label>
          <textarea id="liste" v-model="liste" rows="7" spellcheck="false" placeholder="Awa&#9;Diallo&#9;76 12 34 56&#9;Lafiabougou&#9;Équipe 1&#9;Matin, week-end&#9;Animation" />
        </div>
        <div class="grille-champs">
          <div class="champ">
            <label for="fichier-liste">Ou un fichier CSV</label>
            <input id="fichier-liste" type="file" accept=".csv,.txt,text/csv,text/plain" @change="lireFichier">
          </div>
          <div class="champ">
            <label for="statut-import">Ces personnes sont</label>
            <select id="statut-import" v-model="statutImport">
              <option value="approuvee">Déjà retenues (fiches approuvées)</option>
              <option value="en_attente">Des candidatures (en attente)</option>
            </select>
          </div>
        </div>
        <p class="aide" role="status">
          {{ lues.lignes.length }} ligne{{ lues.lignes.length > 1 ? 's' : '' }} lue{{ lues.lignes.length > 1 ? 's' : '' }}<template v-if="lues.entete">, sans compter la ligne de titres</template>.
          Un numéro déjà dans l'annuaire n'est pas ajouté une seconde fois. Quand une de ces personnes demandera son espace, sa fiche sera reconnue par son numéro.
        </p>
        <div v-if="bilanImport && (bilanImport.erreurs.length || bilanImport.doublons.length)" class="alerte alerte-info" role="note">
          <p v-if="bilanImport.doublons.length">Déjà dans l'annuaire (lignes {{ bilanImport.doublons.join(', ') }}) : laissées de côté.</p>
          <ul v-if="bilanImport.erreurs.length">
            <li v-for="e in bilanImport.erreurs.slice(0, 30)" :key="e.ligne">Ligne {{ e.ligne }} : {{ e.message }}</li>
            <li v-if="bilanImport.erreurs.length > 30">… et {{ bilanImport.erreurs.length - 30 }} autres lignes en erreur.</li>
          </ul>
        </div>
        <div class="boutons">
          <button type="submit" class="bouton" :disabled="envoi || !lues.lignes.length">Importer {{ lues.lignes.length || '' }} ligne{{ lues.lignes.length > 1 ? 's' : '' }}</button>
          <button type="button" class="bouton bouton-discret" @click="importe = false">Fermer</button>
        </div>
      </form>

      <form v-if="edite" class="carte fiche" @submit.prevent="enregistrer">
        <h2>{{ courante ? `${courante.prenom} ${courante.nom}` : 'Nouvelle fiche' }}</h2>
        <p class="rappel">Huit informations de coordination, pas une de plus. Aucune information de santé, même si le bénévole vous en parle.</p>
        <div class="grille-champs">
          <div class="champ"><label for="prenom">Prénom</label><input id="prenom" v-model="fiche.prenom" required maxlength="80"></div>
          <div class="champ"><label for="nom">Nom</label><input id="nom" v-model="fiche.nom" required maxlength="80"></div>
          <div class="champ"><label for="telephone">Téléphone de coordination</label><input id="telephone" v-model="fiche.telephone" type="tel" inputmode="tel" maxlength="40" placeholder="76 12 34 56"></div>
          <div class="champ"><label for="zone">Zone ou quartier</label><input id="zone" v-model="fiche.zone" maxlength="100"></div>
          <div class="champ"><label for="equipe">Équipe</label><input id="equipe" v-model="fiche.equipe" maxlength="100"></div>
          <div class="champ"><label for="role">Rôle dans l'équipe</label><input id="role" v-model="fiche.role" maxlength="80" placeholder="Animation, accueil, digital"></div>
          <div class="champ">
            <label for="statut">Candidature</label>
            <select id="statut" v-model="fiche.statut_demande">
              <option value="en_attente">En attente</option><option value="approuvee">Approuvée</option><option value="refusee">Refusée</option>
            </select>
            <span class="aide">Seule une fiche approuvée reçoit des missions.</span>
          </div>
        </div>
        <fieldset>
          <legend>Disponibilités</legend>
          <div class="choix">
            <label v-for="d in DISPONIBILITES" :key="d.cle">
              <input type="checkbox" :checked="fiche.disponibilites.includes(d.cle)" @change="cocher(d.cle)"> {{ d.libelle }}
            </label>
          </div>
        </fieldset>
        <div class="boutons">
          <button type="submit" class="bouton" :disabled="envoi">Enregistrer la fiche</button>
          <button type="button" class="bouton bouton-discret" @click="edite = null">Fermer</button>
          <template v-if="courante">
            <button type="button" class="bouton" :class="efface ? 'bouton-danger bouton-petit' : 'bouton-discret'" :disabled="envoi" @click="effacer(courante)">{{ efface ? 'Oui, effacer définitivement' : 'Effacer cette fiche' }}</button>
            <button v-if="efface" type="button" class="bouton bouton-discret" @click="efface = false">Non</button>
          </template>
        </div>
        <p v-if="courante" class="aide">
          Une personne peut demander l'effacement de sa fiche. Sans mission, la fiche disparaît. Avec des missions, elle est vidée :
          plus de nom ni de numéro, ses missions à venir sont annulées, celles du passé restent sans nom. Un accès actif se retire d'abord, dans « Accès ».
        </p>
      </form>

      <form class="filtres" role="search" @submit.prevent="lister()">
        <div class="champ"><label for="q">Nom, zone ou équipe</label><input id="q" v-model="filtre.q" type="search" maxlength="80"></div>
        <div class="champ">
          <label for="filtre-statut">Candidatures affichées</label>
          <select id="filtre-statut" v-model="filtre.statut">
            <option value="">Toutes</option><option value="approuvee">Approuvées</option><option value="en_attente">En attente</option><option value="refusee">Refusées</option>
          </select>
        </div>
        <button type="submit" class="bouton bouton-secondaire">Chercher</button>
      </form>

      <p v-if="page && !profils.length" class="aide">Aucune fiche ici.</p>
      <div class="liste-cartes">
        <article v-for="p in profils" :key="p.id" class="carte ligne">
          <header>
            <h2>{{ p.prenom }} {{ p.nom }}</h2>
            <span class="pastille" :class="{ 'pastille-succes': p.statut_demande === 'approuvee', 'pastille-attente': p.statut_demande === 'en_attente', 'pastille-danger': p.statut_demande === 'refusee' }">{{ p.libelle_statut }}</span>
          </header>
          <p>
            <a v-if="p.telephone" :href="`tel:${p.telephone}`">{{ formaterTelephone(p.telephone) }}</a>
            <span v-else class="aide">Sans téléphone</span>
            <template v-for="info in [p.zone, p.equipe, p.role].filter(Boolean)" :key="info"> · {{ info }}</template>
          </p>
          <p v-if="p.disponibilites.length" class="aide">Disponible : {{ p.disponibilites.map(libelleDisponibilite).join(', ').toLowerCase() }}</p>
          <div v-if="page?.editeur" class="boutons"><button type="button" class="bouton bouton-discret" @click="editer(p)">Modifier</button></div>
        </article>
      </div>
      <div v-if="page?.suivant" class="boutons suite"><button type="button" class="bouton bouton-secondaire" @click="lister(true)">Afficher la suite</button></div>
    </AccesRole>
  </section>
</template>

<style scoped>
.filtres { display: grid; gap: 0 12px; grid-template-columns: repeat(auto-fit, minmax(min(100%, 200px), 1fr)); align-items: end; margin-bottom: 8px; }
.filtres .bouton { margin-bottom: 1rem; }
.suite { justify-content: center; margin-top: 14px; }
textarea { width: 100%; font-family: ui-monospace, monospace; font-size: 0.9rem; }
.alerte ul { margin: 4px 0 0; padding-left: 1.2em; }
.alerte p { margin: 0; }
</style>
