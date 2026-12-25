<script setup lang="ts">
import type {
  CampagneResume, CoordonneesNotice, DecisionsEnLot, Demande, Editeur, Habilitation, Membre, NouvelleFiche,
  PageDemandes, PageMembres, Profil, Structure,
} from '~/types/campagnes'

// Qui entre dans Campagnes, avec quel rôle et sur quelles campagnes. Une demande ne donne rien
// avant une décision ; personne ne décide de sa propre demande ni ne modifie son propre accès.
// Les listes arrivent page par page ; les demandes en attente, dans leur ordre d'arrivée.
useSeoMeta({ title: 'Accès', robots: 'noindex' })
const route = useRoute()
const { appeler } = useApiCampagnes()
const { moi, charger: chargerMoi, quandPret } = useMoi()
const ONGLETS = [
  { cle: 'demandes', titre: 'Demandes' }, { cle: 'membres', titre: 'Accès donnés' },
  { cle: 'annuaire', titre: 'Responsable de l\'annuaire' },
  { cle: 'notice', titre: 'Notice' },
]
const onglet = computed(() => ONGLETS.find(o => o.cle === route.query.onglet) ?? ONGLETS[0]!)
const statut = ref<'en_attente' | 'approuvee' | 'refusee'>('en_attente')
const filtreCampagne = ref(String(route.query.campagne ?? '').toUpperCase())
const rechercheDemandes = ref('')
const demandes = ref<Demande[] | null>(null)
const suiteDemandes = ref<string | null>(null)
const enAttente = ref(0)
const membres = ref<Membre[] | null>(null)
const suiteMembres = ref<string | null>(null)
const rechercheMembres = ref('')
const coordinateurs = ref<Membre[]>([])
const campagnes = ref<CampagneResume[]>([])
const structures = ref<Structure[]>([])
const editeur = ref<Editeur | null>(null)
const choixEditeur = ref('')
const coordonnees = ref<CoordonneesNotice | null>(null)
const saisieNotice = reactive({ responsable: '', contact: '' })
const erreur = ref('')
const message = ref('')
const refusDuLot = ref<DecisionsEnLot['refus']>([])
const envoi = ref(false)
// Après un accord : le message WhatsApp prêt à envoyer à la personne.
const bienvenue = ref<{ nom: string; lien: string } | null>(null)
const ouverte = ref<string | null>(null) // demande ou accès en cours d'examen
const refus = ref<string | null>(null)
const note = ref('')
const retrait = ref<string | null>(null)
const choisies = ref<string[]>([])
const campagneDuLot = ref('')

const ROLE_PAR_TYPE: Record<Demande['type'], Habilitation['role']> = {
  benevole: 'benevole', partenaire: 'partenaire', equipe: 'responsable_benevoles',
}
/** Ma propre demande, envoyée avant de recevoir mon rôle : personne n'en décide, je la retire. */
const mienne = (d: Demande) => !!moi.value && d.compte_id === moi.value.compte_id
/** Les bénévoles en attente affichés : ceux qu'un lot peut accepter. */
const acceptables = computed(() => (demandes.value ?? []).filter(d => d.statut === 'en_attente' && d.type === 'benevole' && !d.fiche_trouvee && !mienne(d)))
const lot = computed(() => acceptables.value.filter(d => choisies.value.includes(d.id)))
const lotSansCampagne = computed(() => lot.value.some(d => !d.campagne))

function proposition(d: Demande): Habilitation {
  const ouvertes = campagnes.value.filter(c => c.ouverte)
  return {
    role: ROLE_PAR_TYPE[d.type], toutes_campagnes: false,
    // La campagne que la personne a nommée ; sinon la seule ouverte.
    campagnes: d.campagne ? [d.campagne.reference] : ouvertes.length === 1 ? [ouvertes[0]!.reference] : [],
    structure_id: null, profil_id: null, expire_le: null, espaces: [],
  }
}
const actuelle = (m: Membre): Habilitation => ({
  role: m.role, toutes_campagnes: m.toutes_campagnes, campagnes: [...m.campagnes],
  structure_id: m.structure?.id ?? null, profil_id: m.profil_id, expire_le: m.expire_le, espaces: m.espaces,
})

function filtresDemandes(apres?: string) {
  const q = rechercheDemandes.value.trim()
  return {
    statut: statut.value,
    ...(q ? { q } : {}),
    ...(filtreCampagne.value ? { campagne: filtreCampagne.value } : {}),
    ...(apres ? { apres } : {}),
  }
}
function filtresMembres(apres?: string) {
  const q = rechercheMembres.value.trim()
  return { ...(q ? { q } : {}), ...(apres ? { apres } : {}) }
}

async function charger() {
  if (!moi.value?.gere_les_acces) return
  try {
    const [pageDemandes, pageMembres, pageCoordination] = await Promise.all([
      appeler<PageDemandes>('/api/v1/admin/demandes', { query: filtresDemandes() }),
      appeler<PageMembres>('/api/v1/admin/membres', { query: filtresMembres() }),
      appeler<PageMembres>('/api/v1/admin/membres', { query: { coordination: true, limite: 50 } }),
      (async () => {
        ;[campagnes.value, structures.value, editeur.value] = await Promise.all([
          appeler<CampagneResume[]>('/api/v1/campagnes'),
          appeler<Structure[]>('/api/v1/structures'),
          appeler<Editeur>('/api/v1/admin/editeur-annuaire'),
        ])
      })(),
    ])
    demandes.value = pageDemandes.demandes
    suiteDemandes.value = pageDemandes.suivant
    enAttente.value = pageDemandes.en_attente
    membres.value = pageMembres.membres
    suiteMembres.value = pageMembres.suivant
    coordinateurs.value = pageCoordination.membres.filter(m => !m.expire)
    choisies.value = choisies.value.filter(id => pageDemandes.demandes.some(d => d.id === id))
    if (moi.value?.role === 'proprietaire') {
      coordonnees.value = await appeler<CoordonneesNotice>('/api/v1/admin/notice')
      Object.assign(saisieNotice, { responsable: coordonnees.value.responsable, contact: coordonnees.value.contact })
    }
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

async function suite(liste: 'demandes' | 'membres') {
  try {
    if (liste === 'demandes' && suiteDemandes.value) {
      const page = await appeler<PageDemandes>('/api/v1/admin/demandes', { query: filtresDemandes(suiteDemandes.value) })
      demandes.value = [...(demandes.value ?? []), ...page.demandes]
      suiteDemandes.value = page.suivant
    } else if (liste === 'membres' && suiteMembres.value) {
      const page = await appeler<PageMembres>('/api/v1/admin/membres', { query: filtresMembres(suiteMembres.value) })
      membres.value = [...(membres.value ?? []), ...page.membres]
      suiteMembres.value = page.suivant
    }
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

async function ecrire(action: () => Promise<string>) {
  erreur.value = message.value = ''
  refusDuLot.value = []
  bienvenue.value = null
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

/** Pour un accès modifié à la main : la fiche est créée (par le responsable de l'annuaire), puis liée. */
async function avecFiche(habilitation: Habilitation, fiche: NouvelleFiche | null): Promise<Habilitation> {
  if (!fiche) return habilitation
  const creee = await appeler<Profil>('/api/v1/profils', {
    method: 'POST', body: { ...fiche, statut_demande: 'approuvee' },
  })
  return { ...habilitation, profil_id: creee.id }
}

/** « Votre espace est ouvert », avec le lien de l'écran qui l'attend, au numéro de son compte. */
function messageDeBienvenue(d: Demande, role: Habilitation['role']) {
  if (!d.telephone) return null
  const ecran = role === 'benevole' ? '/benevole/aujourdhui' : role === 'partenaire' ? '/partenaire' : '/campagnes'
  const texte = `Bonjour ${d.nom.split(' ')[0]}, votre demande est acceptée${d.campagne ? ` pour la campagne « ${d.campagne.nom} »` : ''}. Votre espace est ouvert ici : ${window.location.origin}${ecran}`
  return { nom: d.nom, lien: `https://wa.me/${d.telephone.replace(/\D/g, '')}?text=${encodeURIComponent(texte)}` }
}

const accepter = (d: Demande, habilitation: Habilitation, fiche: NouvelleFiche | null, creerFiche: boolean) => ecrire(async () => {
  await appeler(`/api/v1/admin/demandes/${d.id}/decision`, {
    method: 'POST',
    body: {
      action: 'approuver', revision_attendue: d.revision, creer_fiche: creerFiche,
      habilitation: await avecFiche(habilitation, fiche),
    },
  })
  bienvenue.value = messageDeBienvenue(d, habilitation.role)
  return `${d.nom} : accès donné. Son espace s'ouvre à sa prochaine visite.`
})

const retirerLaMienne = () => ecrire(async () => {
  await appeler('/api/v1/demande/retrait', { method: 'POST' })
  return 'Votre ancienne demande est retirée.'
})

const accepterLeLot = () => ecrire(async () => {
  const resultat = await appeler<DecisionsEnLot>('/api/v1/admin/demandes/decisions', {
    method: 'POST',
    body: {
      demandes: lot.value.map(d => ({ id: d.id, revision_attendue: d.revision })),
      campagnes: campagneDuLot.value ? [campagneDuLot.value] : [],
    },
  })
  refusDuLot.value = resultat.refus
  choisies.value = []
  const n = resultat.acceptees.length
  return `${n} bénévole${n > 1 ? 's acceptés' : ' accepté'}${resultat.refus.length ? `, ${resultat.refus.length} à revoir (ci-dessous).` : '.'}`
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

const reglerNotice = () => ecrire(async () => {
  coordonnees.value = await appeler<CoordonneesNotice>('/api/v1/admin/notice', { method: 'PUT', body: { ...saisieNotice } })
  return coordonnees.value.a_valider
    ? 'Enregistré. Tant que le responsable et le contact ne sont pas tous les deux remplis, la notice reste un projet.'
    : 'Enregistré. Les prochaines personnes liront ce responsable et ce contact dans la notice.'
})

const perimetre = (m: Membre) => m.toutes_campagnes ? 'toutes les campagnes' : (m.campagnes.join(', ') || 'aucune campagne')
const toutChoisir = () => {
  choisies.value = lot.value.length === acceptables.value.length ? [] : acceptables.value.map(d => d.id)
}

quandPret(charger, PILOTAGE)
watch([statut, filtreCampagne], charger)
// Un rappel pour l'équipe seulement : les bénévoles et les partenaires ne le voient jamais.
const textesValides = computed(() => String(useRuntimeConfig().public.textesJuridiquesValides) === 'true')
</script>

<template>
  <section class="conteneur">
    <AccesRole :roles="PILOTAGE">
      <RetourCampagne espace="benevoles" />
      <h1>Accès</h1>
      <p v-if="moi && !moi.gere_les_acces" class="alerte alerte-info" role="note">
        Les accès sont gérés par le propriétaire ou par une direction habilitée sur toutes les campagnes.
      </p>
      <template v-else>
        <nav class="onglets" aria-label="Rubriques des accès">
          <NuxtLink v-for="o in ONGLETS" :key="o.cle" :to="{ query: { onglet: o.cle } }" :class="{ actif: o.cle === onglet.cle }">{{ o.titre }}</NuxtLink>
          <NuxtLink to="/structures">Structures</NuxtLink>
        </nav>
        <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
        <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>
        <p v-if="bienvenue"><a :href="bienvenue.lien" target="_blank" rel="noopener noreferrer" class="bouton bouton-secondaire">Prévenir {{ bienvenue.nom }} sur WhatsApp</a></p>
        <div v-if="refusDuLot.length" class="alerte alerte-info" role="note">
          <p><strong>À revoir une par une :</strong></p>
          <ul>
            <li v-for="r in refusDuLot" :key="r.id">{{ r.nom || 'Demande' }} : {{ r.motif }}</li>
          </ul>
        </div>

        <!-- Demandes -->
        <template v-if="onglet.cle === 'demandes'">
          <form class="filtres" role="search" @submit.prevent="charger">
            <div class="champ">
              <label for="statut">Demandes</label>
              <select id="statut" v-model="statut">
                <option value="en_attente">En attente ({{ enAttente }})</option><option value="approuvee">Acceptées</option><option value="refusee">Refusées</option>
              </select>
            </div>
            <div class="champ">
              <label for="filtre-campagne">Pour la campagne</label>
              <select id="filtre-campagne" v-model="filtreCampagne">
                <option value="">Toutes</option>
                <option v-for="c in campagnes" :key="c.reference" :value="c.reference">{{ c.nom }}</option>
              </select>
            </div>
            <div class="champ">
              <label for="recherche-demandes">Chercher une demande par son nom</label>
              <input id="recherche-demandes" v-model="rechercheDemandes" type="search" maxlength="80">
            </div>
            <div class="boutons"><button type="submit" class="bouton bouton-secondaire bouton-petit">Chercher</button></div>
          </form>
          <p v-if="statut === 'en_attente' && demandes?.length" class="aide">
            Une personne inconnue ? Appelez-la avant d'accepter.
          </p>
          <p v-if="demandes && !demandes.length" class="aide">Aucune demande ici.</p>

          <div v-if="acceptables.length > 1" class="carte lot">
            <label class="case"><input type="checkbox" :checked="lot.length === acceptables.length" @change="toutChoisir"> <span>Choisir les {{ acceptables.length }} demandes de bénévoles affichées</span></label>
            <template v-if="lot.length">
              <div v-if="lotSansCampagne || campagneDuLot" class="champ">
                <label for="campagne-lot">Campagne donnée à tous</label>
                <select id="campagne-lot" v-model="campagneDuLot">
                  <option value="">Celle que chacun a demandée</option>
                  <option v-for="c in campagnes.filter(x => x.ouverte)" :key="c.reference" :value="c.reference">{{ c.nom }}</option>
                </select>
                <span v-if="lotSansCampagne && !campagneDuLot" class="aide">Certaines demandes ne nomment pas de campagne : choisissez-en une, ou elles resteront en attente.</span>
              </div>
              <div class="boutons">
                <button type="button" class="bouton" :disabled="envoi" @click="accepterLeLot">Accepter {{ lot.length > 1 ? `ces ${lot.length} bénévoles` : 'ce bénévole' }}</button>
              </div>
              <p class="aide">
                {{ moi?.editeur_annuaire ? 'La fiche de chacun est créée à partir de sa demande.' : 'Les fiches sont créées à partir des demandes : seul le responsable de l\'annuaire accepte en lot.' }}
                Un numéro déjà connu s'examine à part.
              </p>
            </template>
          </div>

          <div class="liste-cartes">
            <article v-for="d in demandes ?? []" :key="d.id" class="carte ligne">
              <header>
                <h2>
                  <label v-if="d.statut === 'en_attente' && d.type === 'benevole' && acceptables.length > 1" class="choix-lot">
                    <input v-model="choisies" type="checkbox" :value="d.id" :aria-label="`Choisir la demande de ${d.nom}`">
                  </label>
                  {{ d.nom }}
                </h2>
                <span class="pastille" :class="{ 'pastille-attente': d.statut === 'en_attente', 'pastille-succes': d.statut === 'approuvee', 'pastille-danger': d.statut === 'refusee' }">{{ d.libelle_statut }}</span>
              </header>
              <p>
                {{ d.libelle_type }}<template v-if="d.campagne"> · {{ d.campagne.nom }}</template><template v-if="d.localite"> · {{ d.localite }}</template>
              </p>
              <p v-if="d.telephone">
                Numéro du compte : <a :href="`tel:${d.telephone}`">{{ formaterTelephone(d.telephone) }}</a>
                <span v-if="d.fiche_trouvee" class="pastille pastille-succes">Déjà dans l'annuaire</span>
              </p>
              <p class="aide">
                Reçue le {{ formaterDateHeure(d.modifiee_le) }} · notice {{ d.accord.notice_version }} acceptée<template v-if="d.charte_version"> · charte {{ d.charte_version }} acceptée</template><template v-if="d.majorite_declaree"> · 18 ans ou plus</template><template v-if="d.tentative > 1"> · {{ d.tentative }}ᵉ envoi</template>
                <template v-if="d.note_decision"> · note : « {{ d.note_decision }} »</template>
              </p>
              <template v-if="d.statut === 'en_attente' && mienne(d)">
                <p class="alerte alerte-info" role="note">
                  C'est votre propre demande, envoyée avant que votre rôle ({{ moi?.libelle_role }}) vous soit donné.
                  Personne ne décide de sa propre demande ; votre espace est déjà ouvert, elle n'a plus d'objet.
                </p>
                <div class="boutons">
                  <button type="button" class="bouton bouton-petit" :disabled="envoi" @click="retirerLaMienne">Retirer ma demande</button>
                </div>
              </template>
              <template v-else-if="d.statut === 'en_attente'">
                <FormulaireHabilitation
                  v-if="ouverte === d.id" :identifiant="`d-${d.id}`" :initial="proposition(d)" :campagnes="campagnes"
                  :structures="structures" :nom="d.nom" :localite="d.localite" :demande="d" :editeur="!!moi?.editeur_annuaire"
                  libelle="Accepter et donner cet accès" :envoi="envoi"
                  @valider="(h, f, creer) => accepter(d, h, f, creer)" @fermer="ouverte = null"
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
          <div v-if="suiteDemandes" class="boutons suite"><button type="button" class="bouton bouton-secondaire" @click="suite('demandes')">Voir la suite</button></div>
        </template>

        <!-- Accès donnés -->
        <template v-else-if="onglet.cle === 'membres'">
          <p class="rappel">Le propriétaire n'est pas dans cette liste.</p>
          <form class="filtres" role="search" @submit.prevent="charger">
            <div class="champ">
              <label for="recherche-membres">Chercher un accès par son nom</label>
              <input id="recherche-membres" v-model="rechercheMembres" type="search" maxlength="80">
            </div>
            <div class="boutons"><button type="submit" class="bouton bouton-secondaire bouton-petit">Chercher</button></div>
          </form>
          <p v-if="membres && !membres.length" class="aide">Aucun accès {{ rechercheMembres.trim() ? 'à ce nom' : 'donné pour le moment' }}.</p>
          <div class="liste-cartes">
            <article v-for="m in membres ?? []" :key="m.id" class="carte ligne" :class="{ inactif: m.statut !== 'actif' || m.expire }">
              <header>
                <h2>{{ m.nom }}</h2>
                <span class="pastille" :class="m.statut === 'actif' && !m.expire ? '' : 'pastille-attente'">{{ m.statut !== 'actif' ? 'Retiré' : m.expire ? 'Expiré' : m.libelle_role }}</span>
              </header>
              <p>{{ m.libelle_role }} · {{ perimetre(m) }}<template v-if="m.structure"> · {{ m.structure.nom }}</template><template v-if="m.espaces.length"> · seulement : {{ m.espaces.map(e => ESPACES[e].nom).join(', ') }}</template></p>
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
          <div v-if="suiteMembres" class="boutons suite"><button type="button" class="bouton bouton-secondaire" @click="suite('membres')">Voir la suite</button></div>
        </template>

        <!-- Responsable et contact cités par la notice -->
        <template v-else-if="onglet.cle === 'notice'">
          <div class="carte fiche">
            <h2>Qui la notice cite</h2>
            <p>Le responsable des données et le contact à qui écrire.</p>
            <form v-if="moi?.role === 'proprietaire'" @submit.prevent="reglerNotice">
              <div class="champ nomination">
                <label for="notice-responsable">Responsable des données</label>
                <input id="notice-responsable" v-model="saisieNotice.responsable" maxlength="200" placeholder="Par exemple : Yasal Santé, Bamako">
              </div>
              <div class="champ nomination">
                <label for="notice-contact">Contact</label>
                <input id="notice-contact" v-model="saisieNotice.contact" maxlength="200" placeholder="Une adresse électronique ou un numéro">
                <span class="aide">Changement tracé ; la notice sera à relire.</span>
              </div>
              <div class="boutons"><button type="submit" class="bouton" :disabled="envoi">Enregistrer</button></div>
            </form>
            <p v-else class="aide">Seul le propriétaire règle ces informations.</p>
            <div v-if="coordonnees && (coordonnees.a_valider || !textesValides)" class="alerte alerte-info" role="note">
              <strong>À l'interne, avant d'accueillir le public</strong>
              <ul class="avant-ouverture">
                <li v-if="coordonnees.a_valider">Remplir le responsable et le contact.</li>
                <template v-if="!textesValides">
                  <li>Faire relire la notice, la charte et « Vos données » par un juriste.</li>
                  <li>Faire la déclaration à l'APDP et confirmer l'hébergement.</li>
                </template>
              </ul>
            </div>
          </div>
        </template>

        <!-- Responsable de l'annuaire -->
        <template v-else>
          <div class="carte fiche">
            <h2>Qui tient l'annuaire des bénévoles</h2>
            <p>Un seul compte tient les fiches. Les autres les lisent.</p>
            <p v-if="editeur?.defini"><strong>{{ editeur.moi ? 'Vous tenez l\'annuaire.' : `${editeur.nom} tient l'annuaire.` }}</strong></p>
            <p v-else><strong>Personne ne tient encore l'annuaire : aucune fiche ne peut être créée.</strong></p>
            <form v-if="moi?.role === 'proprietaire'" @submit.prevent="nommer">
              <div class="champ nomination">
                <label for="editeur">Nommer</label>
                <select id="editeur" v-model="choixEditeur">
                  <option value="">Moi-même</option>
                  <option v-for="m in coordinateurs" :key="m.id" :value="m.id">{{ m.nom }} ({{ m.libelle_role }})</option>
                </select>
                <span class="aide">Direction ou responsable des bénévoles. Changement tracé.</span>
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
.avant-ouverture { margin: 4px 0 0; padding-left: 1.2em; }
h1 { font-size: 1.6rem; }
.filtres { display: flex; flex-wrap: wrap; gap: 0 16px; align-items: end; }
.filtres .champ { min-width: min(100%, 240px); }
.filtres .boutons { margin-bottom: 14px; }
.refus { border-top: 1px dashed var(--bordure); margin-top: 8px; padding-top: 12px; }
.refus .champ, .nomination { max-width: 520px; }
.inactif { background: var(--fond-doux); box-shadow: none; }
.lot { padding: 12px 16px; margin-bottom: 12px; display: grid; gap: 6px; }
.lot .champ { max-width: 420px; }
.choix-lot { margin-right: 6px; }
.choix-lot input { width: 1.15rem; height: 1.15rem; vertical-align: middle; }
.suite { justify-content: center; margin-top: 14px; }
.alerte ul { margin: 4px 0 0; padding-left: 1.2em; }
.alerte p { margin: 0; }
</style>
