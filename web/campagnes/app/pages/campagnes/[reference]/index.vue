<script setup lang="ts">
import type { Campagne, Cycle } from '~/types/campagnes'

// Vue d'ensemble : le cadrage, ce qui manque avant le lancement, les accords consignés et
// l'état de la campagne. Passer à « Prêt » ou « En cours » exige tous les prérequis.
const { reference, campagne, chargerCampagne, erreurCampagne } = useCampagne()
useSeoMeta({ title: () => campagne.value?.nom ?? 'Campagne', robots: 'noindex' })
const { appeler } = useApiCampagnes()
const { quandPret, pilote } = useMoi()
const erreur = ref('')
const message = ref('')
const envoi = ref(false)
const confirme = ref<Cycle | null>(null)
const copie = ref(false)
const accords = reactive({
  validation_direction: false, validation_medicale: false, validation_structure: false,
  relecteur_clinique: '', reference_validations: '',
})

const SUITES: Record<Cycle, { vers: Cycle; libelle: string; grave?: string; discret?: boolean }[]> = {
  brouillon: [{ vers: 'pret', libelle: 'Déclarer la campagne prête' }],
  pret: [
    { vers: 'en_cours', libelle: 'Lancer la campagne' },
    { vers: 'brouillon', libelle: 'Revenir au brouillon', discret: true },
  ],
  en_cours: [{ vers: 'cloturee', libelle: 'Clôturer la campagne', grave: 'Clôturer ? Plus rien ne pourra être modifié : ni activités, ni missions, ni relevés.' }],
  cloturee: [{ vers: 'archivee', libelle: 'Archiver', grave: 'Archiver cette campagne clôturée ?' }],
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
}
watch(campagne, recopier)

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

quandPret(async () => {
  await chargerCampagne()
  recopier(campagne.value)
}, COORDINATION)
</script>

<template>
  <section class="conteneur">
    <AccesRole :roles="COORDINATION">
      <EnteteCampagne :campagne="campagne" :reference="reference" :erreur="erreurCampagne" />
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>

      <template v-if="campagne">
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
            <div v-if="campagne.structure"><dt>Structure</dt><dd>{{ campagne.structure.nom }}</dd></div>
            <div><dt>Relecture par un professionnel</dt><dd>{{ campagne.relecture_clinique_requise ? 'Exigée' : 'Non exigée' }}</dd></div>
            <div v-if="campagne.conservation_jusqu_au"><dt>Données nominatives modifiables jusqu'au</dt><dd>{{ formaterDate(campagne.conservation_jusqu_au) }}</dd></div>
            <div v-if="pilote"><dt>Espace partenaire</dt><dd>{{ campagne.portail_partenaire ? 'Ouvert' : 'Fermé' }}<template v-if="campagne.objectif_partenaire"> · {{ campagne.objectif_partenaire }}</template></dd></div>
          </dl>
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

          <div class="carte fiche">
            <h2>État : {{ campagne.libelle_cycle }}</h2>
            <p v-if="campagne.cycle === 'brouillon'">En brouillon, rien n'est proposé aux bénévoles. « Prête » fige les prérequis ; « En cours » ouvre les missions.</p>
            <p v-else-if="campagne.cycle === 'pret'">La campagne est prête. Lancez-la le jour où les missions commencent.</p>
            <p v-else-if="campagne.cycle === 'en_cours'">La campagne est en cours : missions, relevés et relectures sont ouverts.</p>
            <p v-else>La campagne ne reçoit plus de modification. Son bilan reste consultable.</p>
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
            <div v-if="campagne.cycle === 'brouillon'" class="boutons suppression">
              <BoutonSupprimer
                libelle="Supprimer cette campagne…" :envoi="envoi"
                question="Supprimer ce brouillon, avec ses activités, ses contenus et ses plans ?" @confirmer="supprimer"
              />
            </div>
            <p v-if="campagne.cycle === 'brouillon'" class="aide">Un brouillon créé par erreur se supprime tant qu'il n'a ni mission, ni accès, ni demande en attente.</p>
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
</style>
