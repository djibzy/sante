<script setup lang="ts">
import type { Comptage, EvenementGere } from '~/types/campagnes'

// Les webinaires, exposés et lives de la campagne : les préparer, les annoncer, puis dire ce qui
// s'y est passé. Un événement ne s'annonce que si la campagne est prête (l'API vérifie).
const { reference, campagne, chargerCampagne } = useCampagne()
useSeoMeta({ title: 'Événements', robots: 'noindex' })
const { appeler } = useApiCampagnes()
const { quandPret } = useMoi()
const evenements = ref<EvenementGere[] | null>(null)
const noms = reactive<Record<string, string[]>>({})
const erreur = ref('')
const message = ref('')
const envoi = ref(false)
const edite = ref<string | null>(null) // un identifiant, « nouveau », ou rien

const VIDE = {
  espace: 'sensibilisation' as EvenementGere['espace'], genre: 'webinaire' as EvenementGere['genre'], titre: '', description: '', intervenant: '',
  partenaires: '', jour: '', heure_debut: '', heure_fin: '', lieu: '', lien: '', places: null as number | '' | null, statut: 'brouillon' as EvenementGere['statut'],
  participants: null as Comptage, compte_rendu: '', rediffusion: '',
}
const fiche = reactive({ ...VIDE })
const courant = computed(() => evenements.value?.find(e => e.id === edite.value) ?? null)
const prete = computed(() => !!campagne.value && campagne.value.cycle !== 'brouillon')
const passe = computed(() => !!fiche.jour && fiche.jour <= aujourdHui())
const STATUTS = computed(() => [
  { cle: 'brouillon', nom: 'Brouillon, vu de l\'équipe seulement' },
  ...(prete.value ? [{ cle: 'annonce', nom: 'Annoncé à tous' }] : []),
  ...(prete.value && passe.value ? [{ cle: 'tenu', nom: 'Tenu' }] : []),
  ...(prete.value && courant.value ? [{ cle: 'annule', nom: 'Annulé' }] : []),
])

const geste = (e: EvenementGere) => e.statut === 'annonce' && e.jour <= aujourdHui() ? 'Dire ce qui s\'est passé' : 'Modifier'

async function charger() {
  try {
    evenements.value = await appeler<EvenementGere[]>(`/api/v1/campagnes/${reference.value}/evenements`)
  } catch (e) {
    erreur.value = messageApi(e)
  }
}
function editer(e: EvenementGere | null) {
  erreur.value = message.value = ''
  edite.value = e?.id ?? 'nouveau'
  if (!e) return Object.assign(fiche, VIDE)
  for (const cle of Object.keys(VIDE) as (keyof typeof VIDE)[]) Object.assign(fiche, { [cle]: e[cle] })
  Object.assign(fiche, { heure_debut: pourChampHeure(e.heure_debut), heure_fin: pourChampHeure(e.heure_fin) })
}

async function enregistrer() {
  erreur.value = message.value = ''
  envoi.value = true
  const corps = { ...fiche, heure_debut: fiche.heure_debut || null, heure_fin: fiche.heure_fin || null, places: fiche.places || null }
  try {
    const e = courant.value
      ? await appeler<EvenementGere>(`/api/v1/evenements/${courant.value.id}`, { method: 'PATCH', body: { ...corps, revision_attendue: courant.value.revision } })
      : await appeler<EvenementGere>(`/api/v1/campagnes/${reference.value}/evenements`, { method: 'POST', body: corps })
    message.value = e.statut === 'annonce' ? `« ${e.titre} » est annoncé : tout le monde peut s'inscrire.` : `« ${e.titre} » est enregistré.`
    edite.value = null
    await charger()
  } catch (e) {
    erreur.value = messageApi(e)
    if (estConflit(e)) await charger()
  } finally {
    envoi.value = false
  }
}
async function supprimer() {
  erreur.value = message.value = ''
  envoi.value = true
  try {
    await appeler(`/api/v1/evenements/${edite.value}`, { method: 'DELETE' })
    message.value = 'Supprimé.'
    edite.value = null
    await charger()
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    envoi.value = false
  }
}
async function lireLesNoms(e: EvenementGere) {
  try {
    noms[e.id] = await appeler<string[]>(`/api/v1/evenements/${e.id}/inscrits`)
  } catch (x) {
    erreur.value = messageApi(x)
  }
}
quandPret(() => Promise.all([chargerCampagne(), charger()]), PILOTAGE)
</script>

<template>
  <div class="rubrique">
    <AccesRole :roles="PILOTAGE">
      <div class="entete-page">
        <button v-if="campagne?.ouverte && !edite" type="button" class="bouton" @click="editer(null)">Préparer un événement</button>
      </div>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>

      <form v-if="edite" class="carte fiche" @submit.prevent="enregistrer">
        <h3>{{ courant ? courant.titre : 'Nouvel événement' }}</h3>
        <fieldset>
          <legend>Espace</legend>
          <div class="choix"><label v-for="(x, cle) in ESPACES_EVENEMENT" :key="cle"><input v-model="fiche.espace" type="radio" name="espace" :value="cle"> {{ x.nom }}</label></div>
        </fieldset>
        <fieldset>
          <legend>C'est…</legend>
          <div class="choix"><label v-for="(x, cle) in GENRES_EVENEMENT" :key="cle"><input v-model="fiche.genre" type="radio" name="genre" :value="cle"> {{ x.nom }}</label></div>
        </fieldset>
        <div class="grille-champs">
          <div class="champ large"><label for="titre">Titre</label><input id="titre" v-model="fiche.titre" required minlength="2" maxlength="200" placeholder="Parler du dépistage sans juger"></div>
          <div class="champ large"><label for="description">De quoi l'on parle</label><textarea id="description" v-model="fiche.description" maxlength="600" rows="3" /></div>
          <div class="champ"><label for="jour">Jour</label><ChampDate id="jour" v-model="fiche.jour" required /></div>
          <div class="champ"><label for="debut">Début</label><input id="debut" v-model="fiche.heure_debut" type="time"></div>
          <div class="champ"><label for="fin">Fin</label><input id="fin" v-model="fiche.heure_fin" type="time"></div>
          <div class="champ"><label for="lieu">{{ GENRES_EVENEMENT[fiche.genre].ou }}</label><input id="lieu" v-model="fiche.lieu" maxlength="200" :placeholder="GENRES_EVENEMENT[fiche.genre].exemple"></div>
          <div class="champ">
            <label for="lien">Lien pour rejoindre</label><input id="lien" v-model="fiche.lien" type="url" maxlength="1500" placeholder="https://…">
            <span class="aide">{{ fiche.genre === 'live' ? 'Visible de tous.' : 'Donné aux personnes inscrites seulement.' }}</span>
          </div>
          <div class="champ"><label for="places">Places</label><input id="places" v-model.number="fiche.places" type="number" inputmode="numeric" min="1" max="10000" placeholder="Sans limite"></div>
          <div class="champ">
            <label for="intervenant">Qui parle</label><input id="intervenant" v-model="fiche.intervenant" maxlength="200" placeholder="Dr Keïta, médecin">
            <span class="aide">Tout le monde le lira : demandez son accord.</span>
          </div>
          <div class="champ"><label for="partenaires">Organisé avec</label><input id="partenaires" v-model="fiche.partenaires" maxlength="200" placeholder="Association Jigiya"></div>
        </div>
        <fieldset v-if="courant && passe">
          <legend>Après l'événement</legend>
          <div class="grille-champs">
            <ChampComptage v-model="fiche.participants" identifiant="participants" libelle="Personnes venues" aide="Un total, jamais une liste." />
            <div class="champ"><label for="rediffusion">Lien pour revoir</label><input id="rediffusion" v-model="fiche.rediffusion" type="url" maxlength="1500" placeholder="https://…"></div>
            <div class="champ large"><label for="compte-rendu">Ce qui s'est dit</label><textarea id="compte-rendu" v-model="fiche.compte_rendu" maxlength="600" rows="3" /></div>
          </div>
        </fieldset>
        <div class="champ">
          <label for="statut">État</label>
          <select id="statut" v-model="fiche.statut"><option v-for="s in STATUTS" :key="s.cle" :value="s.cle">{{ s.nom }}</option></select>
          <span v-if="!prete" class="aide">Déclarez la campagne prête dans « Cadrage » pour pouvoir l'annoncer.</span>
        </div>
        <div class="boutons">
          <button type="submit" class="bouton" :disabled="envoi">{{ fiche.statut === 'annonce' && courant?.statut !== 'annonce' ? 'Annoncer' : 'Enregistrer' }}</button>
          <button type="button" class="bouton bouton-discret" @click="edite = null">Fermer</button>
          <BoutonSupprimer v-if="courant && !courant.inscrits" :envoi="envoi" question="Supprimer cet événement ?" @confirmer="supprimer" />
        </div>
      </form>

      <p v-if="evenements && !evenements.length && !edite" class="aide">Rien pour le moment.</p>
      <div class="liste-cartes">
        <article v-for="e in evenements ?? []" :key="e.id" class="carte ligne">
          <header>
            <h3>{{ e.titre }}</h3>
            <span class="pastille" :class="{ 'pastille-succes': e.statut === 'annonce' || e.statut === 'tenu', 'pastille-attente': e.statut === 'brouillon', 'pastille-danger': e.statut === 'annule' }">{{ e.libelle_statut }}</span>
          </header>
          <p>{{ e.libelle_genre }} · {{ e.libelle_espace }} · {{ jourLong(e.jour) }}<template v-if="e.heure_debut">, {{ heureCourte(e.heure_debut) }}</template></p>
          <details v-if="e.inscrits" @toggle="($event.target as HTMLDetailsElement).open && lireLesNoms(e)">
            <summary>{{ e.inscrits }} inscription{{ e.inscrits > 1 ? 's' : '' }}</summary>
            <p>{{ noms[e.id]?.join(', ') ?? 'Chargement…' }}</p>
            <p class="aide">Ces noms s'effacent 30 jours après l'événement.</p>
          </details>
          <div class="boutons">
            <button v-if="campagne?.evaluable" type="button" class="bouton bouton-discret" :aria-label="`${geste(e)} : ${e.titre}`" @click="editer(e)">{{ geste(e) }}</button>
            <NuxtLink v-if="e.statut !== 'brouillon'" :to="`/evenements/${e.id}`" class="bouton bouton-discret" :aria-label="`Voir la page : ${e.titre}`">Voir la page</NuxtLink>
          </div>
        </article>
      </div>
    </AccesRole>
  </div>
</template>

<style scoped>
summary { display: flex; align-items: center; min-height: 40px; font-weight: 650; cursor: pointer; }
</style>
