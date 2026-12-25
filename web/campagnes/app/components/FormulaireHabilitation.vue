<script setup lang="ts">
import type {
  CampagneResume, Demande, Espace, Habilitation, NouvelleFiche, PageProfils, Profil, Structure,
} from '~/types/campagnes'

// Donner un accès : un rôle, des campagnes, et le rattachement qui va avec (la fiche de
// l'annuaire pour un bénévole, la structure pour un partenaire). L'API revérifie tout.
// Pour une demande de bénévole, la fiche vient d'abord de l'annuaire (même numéro que le
// compte), sinon de ce que la personne a proposé : rien n'est retapé.

const props = defineProps<{
  initial: Habilitation
  campagnes: CampagneResume[]
  structures: Structure[]
  nom: string
  localite?: string
  demande?: Demande
  editeur: boolean
  libelle: string
  envoi: boolean
  identifiant: string
}>()
const emit = defineEmits<{
  valider: [habilitation: Habilitation, fiche: NouvelleFiche | null, creerFiche: boolean]
  fermer: []
}>()
const { appeler } = useApiCampagnes()

const fiche = reactive({
  role: props.initial.role,
  toutes_campagnes: props.initial.toutes_campagnes,
  campagnes: [...props.initial.campagnes],
  structure_id: props.initial.structure_id ?? '',
  profil_id: props.initial.profil_id ?? '',
  echeance: props.initial.expire_le?.slice(0, 10) ?? '',
  espaces: props.initial.espaces.length ? [...props.initial.espaces] : [...CLES_ESPACES],
})
// Ce que cette personne fait, en un choix ; « À la carte » coche espace par espace.
const POSTES: { cle: string; nom: string; aide: string; espaces: Espace[] }[] = [
  { cle: 'tout', nom: 'Direction : tout', aide: 'Tous les espaces, et les accès si toutes les campagnes sont cochées.', espaces: CLES_ESPACES },
  { cle: 'tresorier', nom: 'Trésorier', aide: 'Le budget seulement. Peut prendre des missions s\'il le veut.', espaces: ['budget'] },
  { cle: 'publications', nom: 'Chargé des publications', aide: 'Publier, le calendrier, les textes et les chiffres.', espaces: ['publications'] },
  { cle: 'cadrage', nom: 'Chargé du cadrage', aide: 'Objectif, plan, textes, fichiers et accords.', espaces: ['cadrage'] },
  { cle: 'carte', nom: 'À la carte', aide: 'Cochez les espaces ci-dessous.', espaces: [] },
]
const memes = (a: Espace[], b: Espace[]) => a.length === b.length && a.every(e => b.includes(e))
const poste = ref(POSTES.find(p => memes(p.espaces, fiche.espaces))?.cle ?? 'carte')
watch(poste, (cle) => {
  const choisi = POSTES.find(p => p.cle === cle)
  if (choisi?.espaces.length) fiche.espaces = [...choisi.espaces]
})
const morceaux = props.nom.trim().split(/\s+/)
const nouvelle = reactive<NouvelleFiche>({
  prenom: morceaux[0] ?? '', nom: morceaux.slice(1).join(' '),
  telephone: props.demande?.telephone ? formaterTelephone(props.demande.telephone) : '',
  zone: props.localite ?? '',
})
const trouvee = props.demande?.fiche_trouvee ?? null
const proposee = props.demande?.fiche ?? null
type Mode = 'trouvee' | 'demande' | 'existante' | 'nouvelle'
const mode = ref<Mode>(
  trouvee
    ? 'trouvee'
    : proposee && props.editeur
      ? 'demande'
      : props.editeur && !props.initial.profil_id ? 'nouvelle' : 'existante',
)
const recherche = ref(props.nom)
const trouvees = ref<Profil[]>([])
const cherche = ref(false)
const erreur = ref('')

const nominatif = computed(() => fiche.role === 'benevole' || fiche.role === 'partenaire')
// Double casquette : la direction ou le responsable des bénévoles peut aussi agir comme
// bénévole (publier, rendre ses missions), une fois lié à sa propre fiche. C'est facultatif.
const casquette = computed(() => fiche.role === 'direction' || fiche.role === 'responsable_benevoles')
const ouvertes = computed(() => props.campagnes.filter(c => c.ouverte || fiche.campagnes.includes(c.reference)))
const id = (suffixe: string) => `${props.identifiant}-${suffixe}`

watch(() => fiche.role, () => {
  if (nominatif.value) fiche.toutes_campagnes = false
})

async function chercher() {
  erreur.value = ''
  try {
    const page = await appeler<PageProfils>('/api/v1/profils', {
      query: { statut: 'approuvee', limite: 20, ...(recherche.value.trim() ? { q: recherche.value.trim() } : {}) },
    })
    trouvees.value = page.profils
    cherche.value = true
    // Une fiche facultative (double casquette) ne se choisit jamais d'office.
    if (!trouvees.value.some(p => p.id === fiche.profil_id)) fiche.profil_id = !casquette.value && trouvees.value.length === 1 ? trouvees.value[0]!.id : ''
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

onMounted(async () => {
  // La fiche déjà liée (modification d'un accès) reste proposée.
  if (props.initial.profil_id) {
    try {
      trouvees.value = [await appeler<Profil>(`/api/v1/profils/${props.initial.profil_id}`)]
    } catch {
      trouvees.value = []
    }
  } else if (fiche.role === 'benevole' && mode.value === 'existante' && !proposee) {
    await chercher()
  }
})

function envoyer() {
  erreur.value = ''
  if (fiche.role === 'direction' && !fiche.espaces.length) {
    erreur.value = 'Choisissez au moins un espace.'
    return
  }
  const benevole = fiche.role === 'benevole'
  const saFiche = casquette.value ? fiche.profil_id || null : null
  emit('valider', {
    role: fiche.role,
    toutes_campagnes: !nominatif.value && fiche.toutes_campagnes,
    campagnes: !nominatif.value && fiche.toutes_campagnes ? [] : [...fiche.campagnes],
    structure_id: fiche.role === 'partenaire' ? fiche.structure_id || null : null,
    profil_id: !benevole
      ? saFiche
      : mode.value === 'trouvee' ? trouvee!.id : mode.value === 'existante' ? fiche.profil_id || null : null,
    expire_le: fiche.echeance ? `${fiche.echeance}T23:59:59Z` : null,
    // Les cinq espaces : une direction entière, sans limite.
    espaces: fiche.role === 'direction' && fiche.espaces.length < CLES_ESPACES.length ? [...fiche.espaces] : [],
  }, benevole && mode.value === 'nouvelle' ? { ...nouvelle } : null, benevole && mode.value === 'demande')
}
</script>

<template>
  <form class="habilitation" @submit.prevent="envoyer">
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <div class="grille-champs">
      <div class="champ">
        <label :for="id('role')">Rôle</label>
        <select :id="id('role')" v-model="fiche.role">
          <option value="benevole">Bénévole</option>
          <option value="responsable_benevoles">Responsable bénévoles</option>
          <option value="direction">Direction</option>
          <option value="partenaire">Partenaire</option>
        </select>
        <span class="aide">
          <template v-if="fiche.role === 'benevole'">Voit sa fiche et ses missions, rien d'autre.</template>
          <template v-else-if="fiche.role === 'responsable_benevoles'">Tient l'espace Bénévoles : activités, missions, présences, annuaire de ses campagnes.</template>
          <template v-else-if="fiche.role === 'direction'">Conduit la campagne : tous les espaces, ou seulement ceux que vous choisissez.</template>
          <template v-else>Voit seulement ce qui est partagé avec sa structure.</template>
        </span>
      </div>
      <div class="champ">
        <label :for="id('echeance')">Échéance de l'accès (facultatif)</label>
        <ChampDate :id="id('echeance')" v-model="fiche.echeance" :min="aujourdHui()" />
      </div>
    </div>

    <div v-if="fiche.role === 'direction'" class="espaces">
      <div class="champ">
        <label :for="id('poste')">Ce que cette personne voit</label>
        <select :id="id('poste')" v-model="poste">
          <option v-for="p in POSTES" :key="p.cle" :value="p.cle">{{ p.nom }}</option>
        </select>
        <span class="aide">{{ POSTES.find(p => p.cle === poste)?.aide }}</span>
      </div>
      <fieldset v-if="poste === 'carte'">
        <legend>Espaces</legend>
        <div class="choix">
          <label v-for="e in CLES_ESPACES" :key="e"><input v-model="fiche.espaces" type="checkbox" :value="e"> {{ ESPACES[e].nom }}</label>
        </div>
      </fieldset>
    </div>

    <fieldset>
      <legend>Campagnes</legend>
      <div class="choix">
        <label v-if="!nominatif"><input v-model="fiche.toutes_campagnes" type="checkbox"> Toutes les campagnes, y compris les futures</label>
        <template v-if="nominatif || !fiche.toutes_campagnes">
          <label v-for="c in ouvertes" :key="c.reference">
            <input v-model="fiche.campagnes" type="checkbox" :value="c.reference"> {{ c.nom }} ({{ c.reference }})
          </label>
        </template>
      </div>
      <p v-if="!campagnes.length" class="aide">Aucune campagne : ouvrez-en une avant de donner cet accès.</p>
    </fieldset>

    <div v-if="fiche.role === 'partenaire'" class="champ">
      <label :for="id('structure')">Structure du partenaire</label>
      <select :id="id('structure')" v-model="fiche.structure_id" required>
        <option value="" disabled>Choisir…</option>
        <option v-for="s in structures" :key="s.id" :value="s.id">{{ s.nom }}</option>
      </select>
      <span class="aide">Elle n'est pas dans la liste ? <NuxtLink to="/structures">Ajouter une structure</NuxtLink></span>
    </div>

    <fieldset v-if="fiche.role === 'benevole'">
      <legend>Sa fiche dans l'annuaire</legend>
      <div class="choix">
        <label v-if="trouvee"><input v-model="mode" type="radio" value="trouvee"> La fiche qui porte son numéro</label>
        <label v-if="proposee && editeur && !trouvee"><input v-model="mode" type="radio" value="demande"> Créer sa fiche à partir de sa demande</label>
        <label v-if="editeur && !proposee"><input v-model="mode" type="radio" value="nouvelle"> Créer sa fiche</label>
        <label><input v-model="mode" type="radio" value="existante"> Une autre fiche de l'annuaire</label>
      </div>
      <p v-if="mode === 'trouvee' && trouvee" class="encart">
        <strong>{{ trouvee.prenom }} {{ trouvee.nom }}</strong><template v-if="trouvee.zone"> · {{ trouvee.zone }}</template><template v-if="trouvee.equipe"> · {{ trouvee.equipe }}</template>
        <span class="aide">
          Déjà dans l'annuaire avec ce numéro ({{ trouvee.libelle_statut.toLowerCase() }}).
          Le numéro du compte n'est pas vérifié : comparez cette fiche à la demande de {{ nom }}, et rappelez la personne en cas de doute.
          <template v-if="trouvee.statut_demande === 'en_attente'">{{ editeur ? 'L\'accepter retient sa fiche.' : 'Le responsable de l\'annuaire doit d\'abord retenir cette fiche.' }}</template>
        </span>
      </p>
      <p v-else-if="mode === 'demande' && proposee" class="encart">
        <strong>{{ proposee.prenom }} {{ proposee.nom }}</strong><template v-if="proposee.zone"> · {{ proposee.zone }}</template>
        <span class="aide">Sa fiche sera créée avec le numéro de son compte et ce qu'elle a indiqué. L'équipe et le rôle se complètent ensuite dans l'annuaire.</span>
      </p>
      <p v-if="proposee && !editeur && !trouvee" class="aide">
        Sa fiche n'existe pas encore : le responsable de l'annuaire peut accepter cette demande, ou créer la fiche.
      </p>
      <div v-if="mode === 'nouvelle'" class="grille-champs">
        <div class="champ"><label :for="id('prenom')">Prénom</label><input :id="id('prenom')" v-model="nouvelle.prenom" required maxlength="80"></div>
        <div class="champ"><label :for="id('nom')">Nom</label><input :id="id('nom')" v-model="nouvelle.nom" required maxlength="80"></div>
        <div class="champ"><label :for="id('telephone')">Téléphone de coordination</label><input :id="id('telephone')" v-model="nouvelle.telephone" type="tel" inputmode="tel" maxlength="40" placeholder="76 12 34 56"></div>
        <div class="champ"><label :for="id('zone')">Zone ou quartier</label><input :id="id('zone')" v-model="nouvelle.zone" maxlength="100"></div>
      </div>
      <template v-else-if="mode === 'existante'">
        <div class="grille-champs">
          <div class="champ">
            <label :for="id('recherche')">Chercher dans l'annuaire</label>
            <input :id="id('recherche')" v-model="recherche" type="search" maxlength="80" @keydown.enter.prevent="chercher">
          </div>
          <div class="champ">
            <label :for="id('profil')">Fiche</label>
            <select :id="id('profil')" v-model="fiche.profil_id" required>
              <option value="" disabled>Choisir…</option>
              <option v-for="p in trouvees" :key="p.id" :value="p.id">{{ p.prenom }} {{ p.nom }}<template v-if="p.zone"> – {{ p.zone }}</template></option>
            </select>
          </div>
        </div>
        <div class="boutons"><button type="button" class="bouton bouton-secondaire bouton-petit" @click="chercher">Chercher</button></div>
        <p v-if="cherche && !trouvees.length" class="aide">
          Aucune fiche approuvée à ce nom.
          {{ editeur ? 'Choisissez « Créer sa fiche ».' : 'Le responsable de l\'annuaire doit d\'abord créer sa fiche.' }}
        </p>
      </template>
    </fieldset>

    <fieldset v-if="casquette">
      <legend>Sa fiche de bénévole (facultatif)</legend>
      <p class="aide">
        Cette personne garde son rôle et prend aussi des missions comme un bénévole (« Mes missions »), sans autre
        accès. Sans fiche choisie ici, la sienne se crée à son premier passage (ou reprend celle qui porte son numéro).
      </p>
      <div class="grille-champs">
        <div class="champ">
          <label :for="id('recherche-casquette')">Chercher dans l'annuaire</label>
          <input :id="id('recherche-casquette')" v-model="recherche" type="search" maxlength="80" @keydown.enter.prevent="chercher">
        </div>
        <div class="champ">
          <label :for="id('profil-casquette')">Fiche</label>
          <select :id="id('profil-casquette')" v-model="fiche.profil_id">
            <option value="">Aucune : créée à son premier passage</option>
            <option v-for="p in trouvees" :key="p.id" :value="p.id">{{ p.prenom }} {{ p.nom }}<template v-if="p.zone"> – {{ p.zone }}</template></option>
          </select>
        </div>
      </div>
      <div class="boutons"><button type="button" class="bouton bouton-secondaire bouton-petit" @click="chercher">Chercher</button></div>
      <p v-if="cherche && !trouvees.length" class="aide">Aucune fiche approuvée à ce nom : créez-la d'abord dans l'annuaire.</p>
    </fieldset>

    <div class="boutons">
      <button type="submit" class="bouton" :disabled="envoi">{{ libelle }}</button>
      <button type="button" class="bouton bouton-discret" @click="emit('fermer')">Fermer</button>
    </div>
  </form>
</template>

<style scoped>
.habilitation { border-top: 1px dashed var(--bordure); margin-top: 8px; padding-top: 12px; display: grid; gap: 4px; }
.encart { margin: 6px 0; padding: 10px 12px; background: var(--fond-doux); border-radius: 8px; }
.encart .aide { display: block; }
</style>
