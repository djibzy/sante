<script setup lang="ts">
import type {
  CampagneResume, Demande, Editeur, Habilitation, Membre, NouvelleFiche, Profil, Structure,
} from '~/types/campagnes'

// Qui entre dans Campagnes, avec quel rôle et sur quelles campagnes. Une demande ne donne rien
// avant une décision ; personne ne décide de sa propre demande ni ne modifie son propre accès.
useSeoMeta({ title: 'Accès', robots: 'noindex' })
const route = useRoute()
const { appeler } = useApiCampagnes()
const { moi, charger: chargerMoi, quandPret } = useMoi()
const ONGLETS = [
  { cle: 'demandes', titre: 'Demandes' }, { cle: 'membres', titre: 'Accès donnés' },
  { cle: 'annuaire', titre: 'Responsable de l\'annuaire' },
]
const onglet = computed(() => ONGLETS.find(o => o.cle === route.query.onglet) ?? ONGLETS[0]!)
const statut = ref<'en_attente' | 'approuvee' | 'refusee'>('en_attente')
const demandes = ref<Demande[] | null>(null)
const membres = ref<Membre[] | null>(null)
const campagnes = ref<CampagneResume[]>([])
const structures = ref<Structure[]>([])
const editeur = ref<Editeur | null>(null)
const choixEditeur = ref('')
const erreur = ref('')
const message = ref('')
const envoi = ref(false)
const ouverte = ref<string | null>(null) // demande ou accès en cours d'examen
const refus = ref<string | null>(null)
const note = ref('')
const retrait = ref<string | null>(null)

const ROLE_PAR_TYPE: Record<Demande['type'], Habilitation['role']> = {
  benevole: 'benevole', partenaire: 'partenaire', equipe: 'responsable_benevoles',
}
const coordinateurs = computed(() => (membres.value ?? []).filter(
  m => m.statut === 'actif' && !m.expire && ['direction', 'responsable_benevoles'].includes(m.role),
))

function proposition(d: Demande): Habilitation {
  const seule = campagnes.value.filter(c => c.ouverte)
  return {
    role: ROLE_PAR_TYPE[d.type], toutes_campagnes: false,
    campagnes: seule.length === 1 ? [seule[0]!.reference] : [],
    structure_id: null, profil_id: null, expire_le: null,
  }
}
const actuelle = (m: Membre): Habilitation => ({
  role: m.role, toutes_campagnes: m.toutes_campagnes, campagnes: [...m.campagnes],
  structure_id: m.structure?.id ?? null, profil_id: m.profil_id, expire_le: m.expire_le,
})

async function charger() {
  if (!moi.value?.gere_les_acces) return
  try {
    ;[demandes.value, membres.value, campagnes.value, structures.value, editeur.value] = await Promise.all([
      appeler<Demande[]>('/api/v1/admin/demandes', { query: { statut: statut.value } }),
      appeler<Membre[]>('/api/v1/admin/membres'),
      appeler<CampagneResume[]>('/api/v1/campagnes'),
      appeler<Structure[]>('/api/v1/structures'),
      appeler<Editeur>('/api/v1/admin/editeur-annuaire'),
    ])
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

async function ecrire(action: () => Promise<string>) {
  erreur.value = message.value = ''
  envoi.value = true
  try {
    message.value = await action()
    ouverte.value = refus.value = retrait.value = null
    note.value = ''
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    envoi.value = false
    await charger()
  }
}

/** Pour un bénévole sans fiche : la fiche est créée (par le responsable de l'annuaire), puis liée. */
async function avecFiche(habilitation: Habilitation, fiche: NouvelleFiche | null): Promise<Habilitation> {
  if (!fiche) return habilitation
  const creee = await appeler<Profil>('/api/v1/profils', {
    method: 'POST', body: { ...fiche, statut_demande: 'approuvee' },
  })
  return { ...habilitation, profil_id: creee.id }
}

const accepter = (d: Demande, habilitation: Habilitation, fiche: NouvelleFiche | null) => ecrire(async () => {
  await appeler(`/api/v1/admin/demandes/${d.id}/decision`, {
    method: 'POST',
    body: { action: 'approuver', revision_attendue: d.revision, habilitation: await avecFiche(habilitation, fiche) },
  })
  return `${d.nom} : accès donné. Son espace s'ouvre à sa prochaine visite.`
})

const refuser = (d: Demande) => ecrire(async () => {
  await appeler(`/api/v1/admin/demandes/${d.id}/decision`, {
    method: 'POST', body: { action: 'refuser', revision_attendue: d.revision, note: note.value },
  })
  return `${d.nom} : demande refusée.`
})

const modifier = (m: Membre, habilitation: Habilitation, fiche: NouvelleFiche | null) => ecrire(async () => {
  await appeler(`/api/v1/admin/membres/${m.id}`, { method: 'PATCH', body: { ...(await avecFiche(habilitation, fiche)) } })
  return `${m.nom} : accès mis à jour.`
})

const retirer = (m: Membre) => ecrire(async () => {
  await appeler(`/api/v1/admin/membres/${m.id}/retrait`, { method: 'POST' })
  return `${m.nom} : accès retiré.`
})

const nommer = () => ecrire(async () => {
  const nomme = await appeler<Editeur>('/api/v1/admin/editeur-annuaire', {
    method: 'PUT', body: { membre_id: choixEditeur.value || null },
  })
  await chargerMoi(true)
  return `${nomme.moi ? 'Vous tenez' : `${nomme.nom} tient`} désormais l'annuaire des bénévoles.`
})

const perimetre = (m: Membre) => m.toutes_campagnes ? 'toutes les campagnes' : (m.campagnes.join(', ') || 'aucune campagne')

quandPret(charger, PILOTAGE)
watch(statut, charger)
</script>

<template>
  <section class="conteneur">
    <AccesRole :roles="PILOTAGE">
      <h1>Accès</h1>
      <p v-if="moi && !moi.gere_les_acces" class="alerte alerte-info" role="note">
        Les accès sont gérés par le propriétaire ou par une direction habilitée sur toutes les campagnes.
      </p>
      <template v-else>
        <nav class="onglets" aria-label="Rubriques des accès">
          <NuxtLink v-for="o in ONGLETS" :key="o.cle" :to="{ query: { onglet: o.cle } }" :class="{ actif: o.cle === onglet.cle }">{{ o.titre }}</NuxtLink>
        </nav>
        <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
        <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>

        <!-- Demandes -->
        <template v-if="onglet.cle === 'demandes'">
          <div class="champ filtre">
            <label for="statut">Demandes</label>
            <select id="statut" v-model="statut">
              <option value="en_attente">En attente</option><option value="approuvee">Acceptées</option><option value="refusee">Refusées</option>
            </select>
          </div>
          <p v-if="demandes && !demandes.length" class="aide">Aucune demande ici. Une personne demande son espace depuis « Ma demande », après avoir créé son compte.</p>
          <div class="liste-cartes">
            <article v-for="d in demandes ?? []" :key="d.id" class="carte ligne">
              <header>
                <h2>{{ d.nom }}</h2>
                <span class="pastille" :class="{ 'pastille-attente': d.statut === 'en_attente', 'pastille-succes': d.statut === 'approuvee', 'pastille-danger': d.statut === 'refusee' }">{{ d.libelle_statut }}</span>
              </header>
              <p>{{ d.libelle_type }}<template v-if="d.localite"> · {{ d.localite }}</template></p>
              <p class="aide">
                Reçue le {{ formaterDateHeure(d.modifiee_le) }} · notice {{ d.accord.notice_version }} acceptée<template v-if="d.tentative > 1"> · {{ d.tentative }}ᵉ envoi</template>
                <template v-if="d.note_decision"> · note : « {{ d.note_decision }} »</template>
              </p>
              <template v-if="d.statut === 'en_attente'">
                <FormulaireHabilitation
                  v-if="ouverte === d.id" :identifiant="`d-${d.id}`" :initial="proposition(d)" :campagnes="campagnes"
                  :structures="structures" :nom="d.nom" :localite="d.localite" :editeur="!!moi?.editeur_annuaire"
                  libelle="Accepter et donner cet accès" :envoi="envoi"
                  @valider="(h, f) => accepter(d, h, f)" @fermer="ouverte = null"
                />
                <form v-else-if="refus === d.id" class="refus" @submit.prevent="refuser(d)">
                  <div class="champ">
                    <label :for="`note-${d.id}`">Mot pour la personne (facultatif)</label>
                    <input :id="`note-${d.id}`" v-model="note" maxlength="200" placeholder="Les équipes sont complètes pour cette campagne.">
                    <span class="aide">Elle le lira. Jamais d'information de santé.</span>
                  </div>
                  <div class="boutons">
                    <button type="submit" class="bouton bouton-danger bouton-petit" :disabled="envoi">Refuser la demande</button>
                    <button type="button" class="bouton bouton-discret" @click="refus = null">Annuler</button>
                  </div>
                </form>
                <div v-else class="boutons">
                  <button type="button" class="bouton bouton-petit" @click="ouverte = d.id; refus = null">Examiner</button>
                  <button type="button" class="bouton bouton-discret" @click="refus = d.id; ouverte = null">Refuser…</button>
                </div>
              </template>
            </article>
          </div>
        </template>

        <!-- Accès donnés -->
        <template v-else-if="onglet.cle === 'membres'">
          <p class="rappel">Le propriétaire n'est pas dans cette liste : son rôle se donne dans le service Comptes.</p>
          <p v-if="membres && !membres.length" class="aide">Aucun accès donné pour le moment.</p>
          <div class="liste-cartes">
            <article v-for="m in membres ?? []" :key="m.id" class="carte ligne" :class="{ inactif: m.statut !== 'actif' || m.expire }">
              <header>
                <h2>{{ m.nom }}</h2>
                <span class="pastille" :class="m.statut === 'actif' && !m.expire ? '' : 'pastille-attente'">{{ m.statut !== 'actif' ? 'Retiré' : m.expire ? 'Expiré' : m.libelle_role }}</span>
              </header>
              <p>{{ m.libelle_role }} · {{ perimetre(m) }}<template v-if="m.structure"> · {{ m.structure.nom }}</template></p>
              <p v-if="m.expire_le" class="aide">Échéance : {{ formaterDate(m.expire_le) }}</p>
              <FormulaireHabilitation
                v-if="ouverte === m.id" :identifiant="`m-${m.id}`" :initial="actuelle(m)" :campagnes="campagnes"
                :structures="structures" :nom="m.nom" :editeur="!!moi?.editeur_annuaire"
                :libelle="m.statut === 'actif' ? 'Enregistrer cet accès' : 'Rendre cet accès'" :envoi="envoi"
                @valider="(h, f) => modifier(m, h, f)" @fermer="ouverte = null"
              />
              <div v-else class="boutons">
                <button type="button" class="bouton bouton-discret" @click="ouverte = m.id; retrait = null">{{ m.statut === 'actif' ? 'Modifier' : 'Rendre l\'accès…' }}</button>
                <template v-if="m.statut === 'actif'">
                  <button type="button" class="bouton" :class="retrait === m.id ? 'bouton-danger bouton-petit' : 'bouton-discret'" :disabled="envoi" @click="retrait === m.id ? retirer(m) : (retrait = m.id)">{{ retrait === m.id ? 'Oui, retirer cet accès' : 'Retirer l\'accès' }}</button>
                  <button v-if="retrait === m.id" type="button" class="bouton bouton-discret" @click="retrait = null">Non</button>
                </template>
              </div>
            </article>
          </div>
        </template>

        <!-- Responsable de l'annuaire -->
        <template v-else>
          <div class="carte fiche">
            <h2>Qui tient l'annuaire des bénévoles</h2>
            <p>Un seul compte ajoute et corrige les fiches. Les autres membres de la coordination les lisent, dans leur périmètre.</p>
            <p v-if="editeur?.defini"><strong>{{ editeur.moi ? 'Vous tenez l\'annuaire.' : `${editeur.nom} tient l'annuaire.` }}</strong></p>
            <p v-else><strong>Personne ne tient encore l'annuaire : aucune fiche ne peut être créée.</strong></p>
            <form v-if="moi?.role === 'proprietaire'" @submit.prevent="nommer">
              <div class="champ nomination">
                <label for="editeur">Nommer</label>
                <select id="editeur" v-model="choixEditeur">
                  <option value="">Moi-même</option>
                  <option v-for="m in coordinateurs" :key="m.id" :value="m.id">{{ m.nom }} ({{ m.libelle_role }})</option>
                </select>
                <span class="aide">Un membre actif de la direction ou un responsable des bénévoles. Le changement est tracé.</span>
              </div>
              <div class="boutons"><button type="submit" class="bouton" :disabled="envoi">Nommer ce responsable</button></div>
            </form>
            <p v-else class="aide">Seul le propriétaire nomme ce responsable.</p>
          </div>
        </template>
      </template>
    </AccesRole>
  </section>
</template>

<style scoped>
h1 { font-size: 1.6rem; }
.filtre { max-width: 260px; }
.refus { border-top: 1px dashed var(--bordure); margin-top: 8px; padding-top: 12px; }
.refus .champ, .nomination { max-width: 520px; }
.inactif { background: var(--fond-doux); box-shadow: none; }
</style>
