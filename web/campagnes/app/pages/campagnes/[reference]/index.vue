<script setup lang="ts">
import type { Campagne, Cycle, PointDuJour } from '~/types/campagnes'

// Vue d'ensemble : le cadrage, ce qui manque avant le lancement, les accords consignés et
// l'état de la campagne. Passer à « Prêt » ou « En cours » exige tous les prérequis.
const { reference, campagne, chargerCampagne, erreurCampagne } = useCampagne()
useSeoMeta({ title: () => campagne.value?.nom ?? 'Campagne', robots: 'noindex' })
const { appeler, telecharger } = useApiCampagnes()
const { quandPret, pilote, moi } = useMoi()
// Le propriétaire seul supprime définitivement une campagne qui a servi, en retapant sa référence.
const proprietaire = computed(() => moi.value?.role === 'proprietaire')
const suppressionOuverte = ref(false)
const confirmation = ref('')
const point = ref<PointDuJour | null>(null)
const evaluation = reactive({ lecons: '', suites: '' })
const erreur = ref('')
const message = ref('')
const envoi = ref(false)
const confirme = ref<Cycle | null>(null)
const copie = ref(false)
// Après le lancement, les prérequis et les accords se replient : ils sont faits une fois.
const replie = computed(() => pilote.value && !!campagne.value && !['brouillon', 'pret'].includes(campagne.value.cycle))
const accords = reactive({
  validation_direction: false, validation_medicale: false, validation_structure: false,
  relecteur_clinique: '', reference_validations: '',
})

const CLOTURER = 'Clôturer ? Activités, missions et relevés ne pourront plus être modifiés. Le plan, les indicateurs et l\'évaluation restent ouverts jusqu\'à l\'archivage. Vous pourrez la rouvrir tant qu\'elle n\'est pas archivée.'
const SUITES: Record<Cycle, { vers: Cycle; libelle: string; grave?: string; discret?: boolean }[]> = {
  brouillon: [{ vers: 'pret', libelle: 'Déclarer la campagne prête' }],
  pret: [
    { vers: 'en_cours', libelle: 'Lancer la campagne' },
    { vers: 'brouillon', libelle: 'Revenir au brouillon', discret: true },
  ],
  en_cours: [
    { vers: 'en_pause', libelle: 'Mettre en pause', grave: 'Mettre en pause ? Les bénévoles ne pourront plus prendre de nouvelle mission et ne recevront plus de rappel, jusqu\'à la réactivation.' },
    { vers: 'cloturee', libelle: 'Clôturer la campagne', grave: CLOTURER },
  ],
  en_pause: [
    { vers: 'en_cours', libelle: 'Réactiver la campagne' },
    { vers: 'cloturee', libelle: 'Clôturer la campagne', grave: CLOTURER },
  ],
  cloturee: [
    { vers: 'en_cours', libelle: 'Rouvrir la campagne', discret: true, grave: 'Rouvrir cette campagne ? Les missions et les relevés seront de nouveau ouverts.' },
    { vers: 'archivee', libelle: 'Archiver', grave: 'Archiver cette campagne clôturée ? Elle ne pourra plus être rouverte.' },
  ],
  archivee: [],
}
const suites = computed(() => (campagne.value ? SUITES[campagne.value.cycle] : []))
const bloque = (vers: Cycle) => ['pret', 'en_cours'].includes(vers) && !campagne.value?.prerequis?.pret

function recopier(c: Campagne | null) {
  if (!c) return
  Object.assign(accords, {
    validation_direction: c.validation_direction ?? false,
    validation_medicale: c.validation_medicale ?? false,
    validation_structure: c.validation_structure ?? false,
    relecteur_clinique: c.relecteur_clinique ?? '',
    reference_validations: c.reference_validations ?? '',
  })
  Object.assign(evaluation, { lecons: c.lecons, suites: c.suites })
}
watch(campagne, recopier)

/** Le point du jour : ce qui est en retard, bloqué ou attend une décision. */
async function chargerPoint() {
  if (!pilote.value) return
  try {
    point.value = await appeler<PointDuJour>(`/api/v1/campagnes/${reference.value}/pilotage`)
  } catch (e) {
    erreur.value = messageApi(e)
  }
}
const aTraiter = computed(() => {
  const p = point.value
  if (!p) return []
  const base = `/campagnes/${reference.value}`
  const pluriel = (n: number, un: string, plusieurs: string) => `${n} ${n > 1 ? plusieurs : un}`
  // Trois titres suffisent pour s'y retrouver ; la page liée montre le reste.
  const citer = (titres: string[], total = titres.length) =>
    titres.slice(0, 3).join(' ; ') + (total > 3 ? ` ; et ${total - 3} autre${total - 3 > 1 ? 's' : ''}` : '')
  return [
    { n: p.actions.nombre_en_retard, texte: pluriel(p.actions.nombre_en_retard, 'action en retard', 'actions en retard'), detail: citer(p.actions.en_retard.map(a => a.titre), p.actions.nombre_en_retard), vers: `${base}/plan` },
    { n: p.actions.bloquees.length, texte: pluriel(p.actions.bloquees.length, 'action bloquée', 'actions bloquées'), detail: citer(p.actions.bloquees.map(a => `${a.titre} (${a.blocage})`)), vers: `${base}/plan` },
    { n: p.activites.a_preparer.length, texte: pluriel(p.activites.a_preparer.length, 'activité à préparer dans les sept jours', 'activités à préparer dans les sept jours'), detail: citer(p.activites.a_preparer.map(a => a.titre)), vers: `${base}/activites` },
    { n: p.activites.sans_autorisation.length, texte: pluriel(p.activites.sans_autorisation.length, 'lieu sans autorisation obtenue', 'lieux sans autorisation obtenue'), detail: citer(p.activites.sans_autorisation.map(a => a.titre)), vers: `${base}/activites` },
    { n: p.contenus.en_retard, texte: pluriel(p.contenus.en_retard, 'publication prévue et pas encore diffusée', 'publications prévues et pas encore diffusées'), detail: '', vers: `${base}/contenus` },
    { n: p.signalements, texte: pluriel(p.signalements, 'signalement à traiter', 'signalements à traiter'), detail: '', vers: `${base}/signalements` },
    { n: p.risques, texte: pluriel(p.risques, 'risque à traiter', 'risques à traiter'), detail: '', vers: `${base}/plan` },
    { n: p.moyens.partenaires_a_relancer, texte: pluriel(p.moyens.partenaires_a_relancer, 'partenaire à relancer', 'partenaires à relancer'), detail: '', vers: `${base}/moyens` },
    { n: p.moyens.contreparties_dues, texte: pluriel(p.moyens.contreparties_dues, 'contrepartie due à un partenaire', 'contreparties dues à des partenaires'), detail: '', vers: `${base}/moyens` },
    { n: p.moyens.postes_depasses, texte: pluriel(p.moyens.postes_depasses, 'poste du budget dépassé', 'postes du budget dépassés'), detail: '', vers: `${base}/moyens` },
  ].filter(ligne => ligne.n > 0)
})

async function evaluer() {
  if (!campagne.value) return
  erreur.value = message.value = ''
  envoi.value = true
  try {
    await appeler(`/api/v1/campagnes/${reference.value}/evaluation`, {
      method: 'PUT', body: { ...evaluation, revision_attendue: campagne.value.revision },
    })
    message.value = 'Évaluation consignée : elle figure dans le rapport.'
    await chargerCampagne()
  } catch (e) {
    erreur.value = messageApi(e)
    if (estConflit(e)) await chargerCampagne()
  } finally {
    envoi.value = false
  }
}

async function rapport() {
  erreur.value = ''
  try {
    await telecharger(`/api/v1/campagnes/${reference.value}/rapport.pdf`, `rapport-${reference.value}.pdf`)
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

async function ecrire(chemin: string, method: 'PUT' | 'POST', body: Record<string, unknown>, fait: string) {
  if (!campagne.value) return
  erreur.value = message.value = ''
  envoi.value = true
  try {
    campagne.value = await appeler<Campagne>(`/api/v1/campagnes/${reference.value}${chemin}`, {
      method, body: { ...body, revision_attendue: campagne.value.revision },
    })
    message.value = fait
  } catch (e) {
    erreur.value = messageApi(e)
    if (estConflit(e)) await chargerCampagne()
  } finally {
    envoi.value = false
    confirme.value = null
  }
}

const consigner = () => ecrire('/validations', 'PUT', { ...accords }, 'Accords consignés.')

function avancer(suite: { vers: Cycle; libelle: string; grave?: string }) {
  if (suite.grave && confirme.value !== suite.vers) {
    confirme.value = suite.vers
    return
  }
  return ecrire('/cycle', 'POST', { cycle: suite.vers }, 'État de la campagne mis à jour.')
}

// Le lien d'inscription de la campagne, et un message prêt à envoyer (WhatsApp, SMS).
const lienInscription = computed(() => `${useRequestURL().origin}/demande?campagne=${reference.value}`)
const invitation = computed(() => campagne.value
  ? `Rejoignez la campagne « ${campagne.value.nom} » comme bénévole. Créez votre compte, puis envoyez votre demande ici : ${lienInscription.value}`
  : '')

async function copierInvitation() {
  try {
    await navigator.clipboard.writeText(invitation.value)
    copie.value = true
  } catch {
    copie.value = false
    erreur.value = 'La copie n\'a pas marché : sélectionnez le message et copiez-le à la main.'
  }
}

async function recruter(ouvrir: boolean) {
  if (!campagne.value) return
  erreur.value = message.value = ''
  envoi.value = true
  try {
    campagne.value = await appeler<Campagne>(`/api/v1/campagnes/${reference.value}`, {
      method: 'PATCH',
      body: corpsCadrage({ ...cadrageDe(campagne.value), recrutement_ouvert: ouvrir }, campagne.value.revision),
    })
    message.value = ouvrir ? 'Le recrutement est ouvert : partagez le lien d\'inscription.' : 'Le recrutement est fermé.'
  } catch (e) {
    erreur.value = messageApi(e)
    if (estConflit(e)) await chargerCampagne()
  } finally {
    envoi.value = false
  }
}

async function copier() {
  erreur.value = message.value = ''
  envoi.value = true
  try {
    const copie = await appeler<Campagne>(`/api/v1/campagnes/${reference.value}/copie`, { method: 'POST' })
    await navigateTo({ path: `/campagnes/${copie.reference}/cadrage`, query: { copie: reference.value } })
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    envoi.value = false
  }
}

async function supprimer() {
  erreur.value = message.value = ''
  envoi.value = true
  try {
    await appeler(`/api/v1/campagnes/${reference.value}`, { method: 'DELETE' })
    await navigateTo({ path: '/campagnes', query: { supprimee: reference.value } })
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    envoi.value = false
  }
}

async function supprimerDefinitivement() {
  erreur.value = message.value = ''
  envoi.value = true
  try {
    await appeler(`/api/v1/campagnes/${reference.value}/suppression-definitive`, {
      method: 'POST', body: { confirmation: confirmation.value },
    })
    await navigateTo({ path: '/campagnes', query: { supprimee: reference.value } })
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    envoi.value = false
  }
}

quandPret(async () => {
  await chargerCampagne()
  recopier(campagne.value)
  await chargerPoint()
}, COORDINATION)
</script>

<template>
  <section class="conteneur">
    <AccesRole :roles="COORDINATION">
      <EnteteCampagne :campagne="campagne" :reference="reference" :erreur="erreurCampagne" />
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>

      <template v-if="campagne">
        <ListeAValider v-if="pilote" :campagne="campagne" :reference="reference" :demandes="point?.demandes ?? 0" @change="chargerPoint" />

        <div v-if="pilote && point" class="carte fiche point">
          <div class="entete-page">
            <h2>Autres points à suivre</h2>
            <button type="button" class="bouton bouton-secondaire bouton-petit" @click="rapport">Rapport de campagne (PDF)</button>
          </div>
          <p v-if="!aTraiter.length" class="aide">Rien d'autre n'attend aujourd'hui.<template v-if="point.actions.nombre"> {{ point.actions.faites }} action{{ point.actions.faites > 1 ? 's' : '' }} faite{{ point.actions.faites > 1 ? 's' : '' }} sur {{ point.actions.nombre }}.</template></p>
          <ul v-else class="attentes">
            <li v-for="ligne in aTraiter" :key="ligne.texte">
              <NuxtLink :to="ligne.vers">{{ ligne.texte }}</NuxtLink><template v-if="ligne.detail"> : {{ ligne.detail }}</template>
            </li>
          </ul>
        </div>

        <div v-if="pilote" class="carte fiche">
          <h2>Voir la campagne comme…</h2>
          <p class="rappel">L'écran d'un bénévole et celui d'un partenaire, tels qu'ils les voient aujourd'hui. Lecture seule : rien n'y est enregistré.</p>
          <div class="boutons">
            <NuxtLink :to="`/benevole/aujourdhui?apercu=${reference}`" class="bouton bouton-secondaire bouton-petit">Voir comme un bénévole</NuxtLink>
            <NuxtLink :to="`/partenaire?apercu=${reference}`" class="bouton bouton-secondaire bouton-petit">Voir comme un partenaire</NuxtLink>
          </div>
        </div>

        <div v-if="pilote && campagne.ouverte && campagne.prerequis" class="carte fiche">
          <h2>Recrutement des bénévoles : {{ campagne.recrutement_ouvert ? 'ouvert' : 'fermé' }}</h2>
          <template v-if="campagne.recrutement_ouvert">
            <p>Toute personne qui a ce lien peut créer son compte et demander à rejoindre cette campagne. Rien ne lui est ouvert avant votre décision.</p>
            <div class="champ invitation">
              <label for="invitation">Message à envoyer</label>
              <textarea id="invitation" readonly rows="3" :value="invitation" />
            </div>
            <p v-if="copie" class="aide" role="status">Message copié.</p>
            <div class="boutons">
              <button type="button" class="bouton bouton-secondaire bouton-petit" @click="copierInvitation">Copier le message</button>
              <NuxtLink :to="{ path: '/acces', query: { onglet: 'demandes', campagne: reference } }" class="bouton bouton-discret">Voir les demandes</NuxtLink>
              <button type="button" class="bouton bouton-discret" :disabled="envoi" @click="recruter(false)">Fermer le recrutement</button>
            </div>
          </template>
          <template v-else>
            <p>La campagne n'est pas proposée aux personnes qui demandent un espace de bénévole.</p>
            <div class="boutons"><button type="button" class="bouton bouton-secondaire bouton-petit" :disabled="envoi" @click="recruter(true)">Ouvrir le recrutement</button></div>
          </template>
        </div>

        <div class="carte fiche">
          <div class="entete-page">
            <h2>Cadrage</h2>
            <NuxtLink v-if="pilote && campagne.ouverte" :to="`/campagnes/${reference}/cadrage`" class="bouton bouton-secondaire bouton-petit">Modifier le cadrage</NuxtLink>
          </div>
          <dl class="definitions">
            <div v-if="campagne.theme"><dt>Thème</dt><dd>{{ campagne.theme }}</dd></div>
            <div><dt>Mode</dt><dd>{{ campagne.mode === 'mixte' ? 'Terrain et digital' : campagne.mode === 'physique' ? 'Terrain' : 'Digital' }}</dd></div>
            <div><dt>Objectif</dt><dd>{{ campagne.objectif || 'À préciser' }}</dd></div>
            <div><dt>Changement attendu</dt><dd>{{ campagne.changement || 'À préciser' }}</dd></div>
            <div><dt>Public visé</dt><dd>{{ campagne.public || 'À préciser' }}<template v-if="campagne.taille_audience"> (environ {{ nombre(campagne.taille_audience) }})</template></dd></div>
            <div v-if="campagne.mode !== 'digitale'"><dt>Lieux de terrain</dt><dd>{{ campagne.lieux || 'À préciser' }}</dd></div>
            <div v-if="campagne.mode !== 'physique'"><dt>Canaux</dt><dd>{{ campagne.canaux.join(', ') || 'À préciser' }}</dd></div>
            <div v-if="campagne.langues"><dt>Langues</dt><dd>{{ campagne.langues }}</dd></div>
            <div v-if="campagne.constat"><dt>Situation de départ</dt><dd>{{ campagne.constat }}<template v-if="campagne.sources_constat"> ({{ campagne.sources_constat }})</template></dd></div>
            <div v-if="campagne.structure"><dt>Structure</dt><dd>{{ campagne.structure.nom }}</dd></div>
            <div><dt>Relecture par un professionnel</dt><dd>{{ campagne.relecture_clinique_requise ? 'Exigée' : 'Non exigée' }}</dd></div>
            <div v-if="campagne.conservation_jusqu_au"><dt>Données nominatives modifiables jusqu'au</dt><dd>{{ formaterDate(campagne.conservation_jusqu_au) }}</dd></div>
            <div v-if="pilote"><dt>Espace partenaire</dt><dd>{{ campagne.portail_partenaire ? 'Ouvert' : 'Fermé' }}<template v-if="campagne.objectif_partenaire"> · {{ campagne.objectif_partenaire }}</template></dd></div>
          </dl>
        </div>


        <!-- Une campagne lancée ne montre plus sa préparation en grand : elle est faite une fois,
             avant le lancement ; elle reste lisible d'un clic. -->
        <component :is="replie ? 'details' : 'div'" :class="{ 'carte preparation-faite': replie }">
          <summary v-if="replie">Préparation faite avant le lancement : prérequis et accords</summary>
          <template v-if="pilote && campagne.prerequis">
          <div class="carte fiche">
            <h2>Avant le lancement</h2>
            <ul class="controles">
              <li v-for="c in campagne.prerequis.controles" :key="c.cle" :class="{ fait: c.ok }">
                <span class="marque" aria-hidden="true">{{ c.ok ? '✓' : '○' }}</span>
                <span>{{ c.libelle }}<span class="visuellement-cache">{{ c.ok ? ' : fait' : ' : à faire' }}</span></span>
              </li>
            </ul>
          </div>

          <form v-if="campagne.ouverte" class="carte fiche" @submit.prevent="consigner">
            <h2>Accords obtenus</h2>
            <p class="rappel">Cochez ce qui a réellement été décidé, et citez où la décision est écrite. Ces cases n'ont de valeur que si la référence existe.</p>
            <label class="case">
              <input v-model="accords.validation_direction" type="checkbox">
              <span>La direction approuve le lancement.</span>
            </label>
            <template v-if="campagne.relecture_clinique_requise">
              <label class="case">
                <input v-model="accords.validation_medicale" type="checkbox">
                <span>Le fond a été relu par un professionnel désigné.</span>
              </label>
              <div class="champ">
                <label for="relecteur">Nom du relecteur</label>
                <input id="relecteur" v-model="accords.relecteur_clinique" maxlength="120" placeholder="Dr …">
              </div>
            </template>
            <label v-if="campagne.structure" class="case">
              <input v-model="accords.validation_structure" type="checkbox">
              <span>{{ campagne.structure.nom }} approuve le périmètre.</span>
            </label>
            <div class="champ">
              <label for="reference-accords">Référence des décisions</label>
              <input id="reference-accords" v-model="accords.reference_validations" maxlength="200" placeholder="Compte rendu du 28 novembre">
            </div>
            <div class="boutons"><button type="submit" class="bouton bouton-secondaire" :disabled="envoi">Consigner les accords</button></div>
          </form>

          </template>
        </component>

        <template v-if="pilote && campagne.prerequis">
          <div class="carte fiche">
            <h2>État : {{ campagne.libelle_cycle }}</h2>
            <p v-if="campagne.cycle === 'brouillon'">En brouillon, rien n'est proposé aux bénévoles. « Prête » fige les prérequis ; « En cours » ouvre les missions.</p>
            <p v-else-if="campagne.cycle === 'pret'">La campagne est prête. Lancez-la le jour où les missions commencent.</p>
            <p v-else-if="campagne.cycle === 'en_cours'">La campagne est en cours : missions, relevés et relectures sont ouverts.</p>
            <p v-else-if="campagne.cycle === 'en_pause'">La campagne est en pause : les bénévoles ne prennent plus de nouvelle mission et ne reçoivent plus de rappel. Vous continuez de préparer ; réactivez-la quand vous êtes prêts.</p>
            <p v-else-if="campagne.cycle === 'cloturee'">La campagne est clôturée : activités, missions et relevés ne changent plus. Le plan, les indicateurs et l'évaluation se complètent encore, jusqu'à l'archivage.</p>
            <p v-else>La campagne est archivée : elle ne reçoit plus de modification. Son bilan et son rapport restent consultables.</p>
            <p v-if="!campagne.prerequis.pret && ['brouillon', 'pret'].includes(campagne.cycle)" class="aide">
              Il manque : {{ campagne.prerequis.manquants.join(' ; ') }}.
            </p>
            <p v-if="confirme" class="alerte alerte-info" role="alert">{{ suites.find(s => s.vers === confirme)?.grave }}</p>
            <div class="boutons">
              <button
                v-for="s in suites" :key="s.vers" type="button" class="bouton"
                :class="{ 'bouton-discret': s.discret, 'bouton-danger': confirme === s.vers }"
                :disabled="envoi || bloque(s.vers)" @click="avancer(s)"
              >{{ confirme === s.vers ? 'Oui, confirmer' : s.libelle }}</button>
              <button v-if="confirme" type="button" class="bouton bouton-discret" @click="confirme = null">Annuler</button>
            </div>
            <template v-if="moi?.toutes_campagnes">
              <div class="boutons suppression"><button type="button" class="bouton bouton-secondaire" :disabled="envoi" @click="copier">Copier cette campagne</button></div>
              <p class="aide">Pour repartir de celle-ci : le cadrage, les activités et les textes se recopient dans un brouillon, sans dates, sans bénévoles et sans accords.</p>
            </template>
            <div v-if="campagne.cycle === 'brouillon'" class="boutons suppression">
              <BoutonSupprimer
                libelle="Supprimer cette campagne…" :envoi="envoi"
                question="Supprimer ce brouillon, avec ses activités, ses contenus et ses plans ?" @confirmer="supprimer"
              />
            </div>
            <p v-if="campagne.cycle === 'brouillon'" class="aide">Un brouillon créé par erreur se supprime tant qu'il n'a ni mission, ni accès, ni demande en attente.</p>
            <div v-if="proprietaire" class="suppression">
              <button v-if="!suppressionOuverte" type="button" class="bouton bouton-discret" @click="suppressionOuverte = true">Supprimer définitivement cette campagne…</button>
              <form v-else class="definitive" @submit.prevent="supprimerDefinitivement">
                <p class="alerte alerte-erreur" role="alert">
                  <strong>Sans retour.</strong> La campagne part avec ses missions, relevés, activités, publications, fichiers,
                  budget, partenariats, indicateurs et messages. Les bénévoles restent : leurs fiches dans l'annuaire et leurs comptes.
                </p>
                <div class="champ">
                  <label for="confirmation-suppression">Pour confirmer, retapez la référence : <strong>{{ campagne.reference }}</strong></label>
                  <input id="confirmation-suppression" v-model="confirmation" maxlength="40" autocomplete="off">
                </div>
                <div class="boutons">
                  <button type="submit" class="bouton bouton-danger" :disabled="envoi || confirmation.trim().toUpperCase() !== campagne.reference.toUpperCase()">Supprimer définitivement</button>
                  <button type="button" class="bouton bouton-discret" @click="suppressionOuverte = false; confirmation = ''">Annuler</button>
                </div>
              </form>
            </div>
          </div>

          <form v-if="campagne.evaluable" class="carte fiche" @submit.prevent="evaluer">
            <h2>Évaluation</h2>
            <p class="rappel">Ce que la campagne apprend, pendant qu'on s'en souvient. Deux phrases suffisent ; elles figurent dans le rapport. L'avis des bénévoles et les indicateurs sont dans le bilan.</p>
            <div class="champ large-champ">
              <label for="lecons">Ce que l'on retient</label>
              <textarea id="lecons" v-model="evaluation.lecons" rows="2" maxlength="200" placeholder="Les causeries du soir attirent davantage que celles du matin" />
            </div>
            <div class="champ large-champ">
              <label for="suites">Suites à donner</label>
              <textarea id="suites" v-model="evaluation.suites" rows="2" maxlength="200" placeholder="Refaire en mars avec deux lycées de plus" />
            </div>
            <div class="boutons"><button type="submit" class="bouton bouton-secondaire" :disabled="envoi">Consigner l'évaluation</button></div>
          </form>
          <div v-else-if="campagne.lecons || campagne.suites" class="carte fiche">
            <h2>Évaluation</h2>
            <dl class="definitions">
              <div v-if="campagne.lecons"><dt>Ce que l'on retient</dt><dd>{{ campagne.lecons }}</dd></div>
              <div v-if="campagne.suites"><dt>Suites à donner</dt><dd>{{ campagne.suites }}</dd></div>
            </dl>
          </div>
        </template>
      </template>
    </AccesRole>
  </section>
</template>

<style scoped>
.fiche .entete-page { margin: 0; }
.controles { list-style: none; margin: 0; padding: 0; display: grid; gap: 6px; }
.controles li { display: flex; gap: 10px; align-items: baseline; }
.controles .marque { width: 1.2em; font-weight: 800; color: var(--texte-doux); }
.controles .fait .marque { color: var(--succes); }
.fiche .champ { max-width: 480px; }
.fiche .invitation { max-width: 640px; }
.invitation textarea { width: 100%; }
.suppression { margin-top: 10px; padding-top: 10px; border-top: 1px dashed var(--bordure); }
.attentes { margin: 0; padding-left: 1.2em; display: grid; gap: 4px; }
.fiche .large-champ { max-width: 640px; }
.large-champ textarea { width: 100%; }
.preparation-faite { padding: 12px 16px; }
.preparation-faite > summary { cursor: pointer; font-weight: 700; }
.preparation-faite[open] > summary { margin-bottom: 12px; }
</style>
