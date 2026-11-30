<script setup lang="ts">
import type { CampagneResume, Habilitation, NouvelleFiche, PageProfils, Profil, Structure } from '~/types/campagnes'

// Donner un accès : un rôle, des campagnes, et le rattachement qui va avec (la fiche de
// l'annuaire pour un bénévole, la structure pour un partenaire). L'API revérifie tout.

const props = defineProps<{
  initial: Habilitation
  campagnes: CampagneResume[]
  structures: Structure[]
  nom: string
  localite?: string
  editeur: boolean
  libelle: string
  envoi: boolean
  identifiant: string
}>()
const emit = defineEmits<{
  valider: [habilitation: Habilitation, fiche: NouvelleFiche | null]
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
})
const morceaux = props.nom.trim().split(/\s+/)
const nouvelle = reactive<NouvelleFiche>({
  prenom: morceaux[0] ?? '', nom: morceaux.slice(1).join(' '), telephone: '', zone: props.localite ?? '',
})
const mode = ref<'existante' | 'nouvelle'>(props.editeur && !props.initial.profil_id ? 'nouvelle' : 'existante')
const recherche = ref(props.nom)
const trouvees = ref<Profil[]>([])
const cherche = ref(false)
const erreur = ref('')

const nominatif = computed(() => fiche.role === 'benevole' || fiche.role === 'partenaire')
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
    if (!trouvees.value.some(p => p.id === fiche.profil_id)) fiche.profil_id = trouvees.value.length === 1 ? trouvees.value[0]!.id : ''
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
  } else if (fiche.role === 'benevole' && mode.value === 'existante') {
    await chercher()
  }
})

function envoyer() {
  const benevole = fiche.role === 'benevole'
  emit('valider', {
    role: fiche.role,
    toutes_campagnes: !nominatif.value && fiche.toutes_campagnes,
    campagnes: !nominatif.value && fiche.toutes_campagnes ? [] : [...fiche.campagnes],
    structure_id: fiche.role === 'partenaire' ? fiche.structure_id || null : null,
    profil_id: benevole && mode.value === 'existante' ? fiche.profil_id || null : null,
    expire_le: fiche.echeance ? `${fiche.echeance}T23:59:59Z` : null,
  }, benevole && mode.value === 'nouvelle' ? { ...nouvelle } : null)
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
          <template v-else-if="fiche.role === 'responsable_benevoles'">Lit le cadrage, tient les activités et les missions, lit l'annuaire de ses campagnes.</template>
          <template v-else-if="fiche.role === 'direction'">Cadre, valide les contenus, compose les plans, relit les relevés, lit le bilan.</template>
          <template v-else>Voit seulement ce qui est partagé avec sa structure.</template>
        </span>
      </div>
      <div class="champ">
        <label :for="id('echeance')">Échéance de l'accès (facultatif)</label>
        <input :id="id('echeance')" v-model="fiche.echeance" type="date" :min="aujourdHui()">
      </div>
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
        <label v-if="editeur"><input v-model="mode" type="radio" value="nouvelle"> Créer sa fiche</label>
        <label><input v-model="mode" type="radio" value="existante"> Fiche déjà dans l'annuaire</label>
      </div>
      <div v-if="mode === 'nouvelle'" class="grille-champs">
        <div class="champ"><label :for="id('prenom')">Prénom</label><input :id="id('prenom')" v-model="nouvelle.prenom" required maxlength="80"></div>
        <div class="champ"><label :for="id('nom')">Nom</label><input :id="id('nom')" v-model="nouvelle.nom" required maxlength="80"></div>
        <div class="champ"><label :for="id('telephone')">Téléphone de coordination</label><input :id="id('telephone')" v-model="nouvelle.telephone" type="tel" inputmode="tel" maxlength="40" placeholder="76 12 34 56"></div>
        <div class="champ"><label :for="id('zone')">Zone ou quartier</label><input :id="id('zone')" v-model="nouvelle.zone" maxlength="100"></div>
      </div>
      <template v-else>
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

    <div class="boutons">
      <button type="submit" class="bouton" :disabled="envoi">{{ libelle }}</button>
      <button type="button" class="bouton bouton-discret" @click="emit('fermer')">Fermer</button>
    </div>
  </form>
</template>

<style scoped>
.habilitation { border-top: 1px dashed var(--bordure); margin-top: 8px; padding-top: 12px; display: grid; gap: 4px; }
</style>
