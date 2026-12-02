<script setup lang="ts">
import type { Action, PlanAction, Risque, Risques } from '~/types/campagnes'

// Le plan d'action de la campagne, étape par étape : qui fait quoi, pour quand, après quoi,
// avec quelle preuve. Puis ses risques et leurs parades. La direction écrit, la coordination lit.
const { reference, campagne, chargerCampagne, erreurCampagne } = useCampagne()
useSeoMeta({ title: 'Plan d\'action', robots: 'noindex' })
const { appeler } = useApiCampagnes()
const { quandPret, pilote } = useMoi()
const plan = ref<PlanAction | null>(null)
const risques = ref<Risques | null>(null)
const erreur = ref('')
const message = ref('')
const envoi = ref(false)
const edite = ref<string | null>(null) // id d'action, « nouvelle » ou rien
const editeRisque = ref<string | null>(null)

const VIDE = {
  titre: '', phase: 'mise_en_oeuvre', responsable: '', echeance: '', statut: 'a_faire',
  depend_de: '', preuve: '', blocage: '',
}
const fiche = reactive({ ...VIDE })
const RISQUE_VIDE = { titre: '', probabilite: 'moyenne', gravite: 'moyenne', parade: '', responsable: '', statut: 'ouvert' }
const risque = reactive({ ...RISQUE_VIDE })
// Tant que la campagne n'est pas archivée : le plan se tient à jour après la clôture aussi.
const modifiable = computed(() => pilote.value && campagne.value?.cycle !== 'archivee')
const parPhase = computed(() => (plan.value?.phases ?? [])
  .map(phase => ({ ...phase, actions: (plan.value?.actions ?? []).filter(a => a.phase === phase.cle) }))
  .filter(phase => phase.actions.length))
const faites = computed(() => (plan.value?.actions ?? []).filter(a => a.statut === 'faite').length)

async function charger() {
  try {
    const [lePlan, lesRisques] = await Promise.all([
      appeler<PlanAction>(`/api/v1/campagnes/${reference.value}/actions`),
      appeler<Risques>(`/api/v1/campagnes/${reference.value}/risques`),
    ])
    plan.value = lePlan
    risques.value = lesRisques
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

async function envoyer(action: () => Promise<unknown>, fait: string) {
  erreur.value = message.value = ''
  envoi.value = true
  try {
    await action()
    message.value = fait
    edite.value = editeRisque.value = null
  } catch (e) {
    erreur.value = messageApi(e)
    if (estConflit(e)) edite.value = editeRisque.value = null
  } finally {
    envoi.value = false
    await charger()
  }
}

const proposer = () => envoyer(
  () => appeler(`/api/v1/campagnes/${reference.value}/actions/plan-type`, { method: 'POST' }),
  'Plan type proposé : corrigez les actions, les dates et les responsables.',
)

function editer(a: Action | null) {
  erreur.value = message.value = ''
  edite.value = a?.id ?? 'nouvelle'
  Object.assign(fiche, a
    ? {
        titre: a.titre, phase: a.phase, responsable: a.responsable, echeance: a.echeance ?? '',
        statut: a.statut, depend_de: a.depend_de ?? '', preuve: a.preuve, blocage: a.blocage,
      }
    : VIDE)
}

function enregistrer() {
  const courante = plan.value?.actions.find(a => a.id === edite.value)
  const corps = { ...fiche, echeance: fiche.echeance || null, depend_de: fiche.depend_de || null }
  return envoyer(
    () => courante
      ? appeler(`/api/v1/actions/${courante.id}`, { method: 'PATCH', body: { ...corps, revision_attendue: courante.revision } })
      : appeler(`/api/v1/campagnes/${reference.value}/actions`, { method: 'POST', body: corps }),
    `« ${fiche.titre} » enregistrée.`,
  )
}

const supprimer = () => envoyer(
  () => appeler(`/api/v1/actions/${edite.value}`, { method: 'DELETE' }), 'Action retirée du plan.',
)

function editerRisque(r: Risque | null) {
  erreur.value = message.value = ''
  editeRisque.value = r?.id ?? 'nouveau'
  Object.assign(risque, r
    ? { titre: r.titre, probabilite: r.probabilite, gravite: r.gravite, parade: r.parade, responsable: r.responsable, statut: r.statut }
    : RISQUE_VIDE)
}

function enregistrerRisque() {
  const courant = risques.value?.risques.find(r => r.id === editeRisque.value)
  return envoyer(
    () => courant
      ? appeler(`/api/v1/risques/${courant.id}`, { method: 'PATCH', body: { ...risque, revision_attendue: courant.revision } })
      : appeler(`/api/v1/campagnes/${reference.value}/risques`, { method: 'POST', body: { ...risque } }),
    `« ${risque.titre} » enregistré.`,
  )
}

const supprimerRisque = () => envoyer(
  () => appeler(`/api/v1/risques/${editeRisque.value}`, { method: 'DELETE' }), 'Risque retiré.',
)

quandPret(() => Promise.all([chargerCampagne(), charger()]), COORDINATION)
</script>

<template>
  <section class="conteneur">
    <AccesRole :roles="COORDINATION">
      <EnteteCampagne :campagne="campagne" :reference="reference" :erreur="erreurCampagne" />
      <div class="entete-page">
        <h2>Plan d'action<template v-if="plan?.actions.length"> · {{ faites }} sur {{ plan.actions.length }} faite{{ faites > 1 ? 's' : '' }}</template></h2>
        <button v-if="modifiable && edite !== 'nouvelle'" type="button" class="bouton" @click="editer(null)">Ajouter une action</button>
      </div>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>

      <div v-if="plan && !plan.actions.length" class="carte fiche">
        <p>Ce plan est vide. Le plan type propose dix-sept actions, de l'analyse de départ à l'évaluation, datées d'après le début et la fin de la campagne. C'est une proposition : vous corrigez tout ensuite.</p>
        <div v-if="modifiable && campagne?.ouverte" class="boutons"><button type="button" class="bouton bouton-secondaire" :disabled="envoi" @click="proposer">Proposer un plan type</button></div>
      </div>

      <form v-if="edite && plan" class="carte fiche" @submit.prevent="enregistrer">
        <h3>{{ edite === 'nouvelle' ? 'Nouvelle action' : fiche.titre }}</h3>
        <div class="grille-champs">
          <div class="champ large"><label for="titre">Action</label><input id="titre" v-model="fiche.titre" required minlength="2" maxlength="200" placeholder="Réserver la sonorisation"></div>
          <div class="champ">
            <label for="phase">Étape</label>
            <select id="phase" v-model="fiche.phase"><option v-for="p in plan.phases" :key="p.cle" :value="p.cle">{{ p.libelle }}</option></select>
          </div>
          <div class="champ"><label for="responsable">Responsable</label><input id="responsable" v-model="fiche.responsable" maxlength="120"></div>
          <div class="champ"><label for="echeance">Échéance</label><input id="echeance" v-model="fiche.echeance" type="date"></div>
          <div class="champ">
            <label for="statut">État</label>
            <select id="statut" v-model="fiche.statut"><option v-for="s in plan.statuts" :key="s.cle" :value="s.cle">{{ s.libelle }}</option></select>
          </div>
          <div class="champ large">
            <label for="depend">À faire après</label>
            <select id="depend" v-model="fiche.depend_de">
              <option value="">Aucune autre action</option>
              <option v-for="a in plan.actions.filter(x => x.id !== edite)" :key="a.id" :value="a.id">{{ a.titre }}</option>
            </select>
          </div>
          <div class="champ large">
            <label for="preuve">Preuve</label>
            <input id="preuve" v-model="fiche.preuve" maxlength="200" :required="fiche.statut === 'faite'" placeholder="Compte rendu du 3 décembre">
            <span class="aide">Où l'on peut vérifier que c'est fait. Obligatoire pour « Faite ».</span>
          </div>
          <div v-if="fiche.statut === 'bloquee' || fiche.blocage" class="champ large">
            <label for="blocage">Ce qui bloque</label>
            <input id="blocage" v-model="fiche.blocage" maxlength="200" :required="fiche.statut === 'bloquee'">
          </div>
        </div>
        <p class="aide">{{ plan.avertissement }}</p>
        <div class="boutons">
          <button type="submit" class="bouton" :disabled="envoi">Enregistrer</button>
          <button type="button" class="bouton bouton-discret" @click="edite = null">Fermer</button>
          <BoutonSupprimer v-if="edite !== 'nouvelle'" :envoi="envoi" question="Retirer cette action du plan ?" @confirmer="supprimer" />
        </div>
      </form>

      <section v-for="phase in parPhase" :key="phase.cle" :aria-label="phase.libelle">
        <h3 class="phase">{{ phase.libelle }}</h3>
        <div class="liste-cartes">
          <article v-for="a in phase.actions" :key="a.id" class="carte ligne" :class="{ close: a.statut === 'faite' || a.statut === 'abandonnee' }">
            <header>
              <h4>{{ a.titre }}</h4>
              <span class="pastille" :class="{ 'pastille-succes': a.statut === 'faite', 'pastille-danger': a.statut === 'bloquee' || a.en_retard, 'pastille-attente': a.statut === 'a_faire' && !a.en_retard }">{{ a.en_retard && a.statut !== 'bloquee' ? 'En retard' : a.libelle_statut }}</span>
            </header>
            <p class="aide">
              {{ a.responsable || 'Sans responsable' }}<template v-if="a.echeance"> · pour le {{ jourLong(a.echeance) }}</template>
              <template v-if="a.attend"> · après « {{ a.attend }} »</template>
            </p>
            <p v-if="a.statut === 'bloquee' && a.blocage"><strong>Bloquée :</strong> {{ a.blocage }}</p>
            <p v-if="a.preuve" class="aide">Preuve : {{ a.preuve }}</p>
            <div v-if="modifiable" class="boutons"><button type="button" class="bouton bouton-discret" @click="editer(a)">Modifier, noter l'avancement</button></div>
          </article>
        </div>
      </section>

      <div class="entete-page risques">
        <h2>Risques</h2>
        <button v-if="modifiable && editeRisque !== 'nouveau'" type="button" class="bouton bouton-secondaire" @click="editerRisque(null)">Noter un risque</button>
      </div>
      <form v-if="editeRisque && risques" class="carte fiche" @submit.prevent="enregistrerRisque">
        <h3>{{ editeRisque === 'nouveau' ? 'Nouveau risque' : risque.titre }}</h3>
        <div class="grille-champs">
          <div class="champ large"><label for="risque">Ce qui peut arriver</label><input id="risque" v-model="risque.titre" required minlength="2" maxlength="200" placeholder="Pluie le jour de la séance"></div>
          <div class="champ">
            <label for="probabilite">Probabilité</label>
            <select id="probabilite" v-model="risque.probabilite"><option v-for="n in risques.niveaux" :key="n.cle" :value="n.cle">{{ n.libelle }}</option></select>
          </div>
          <div class="champ">
            <label for="gravite">Gravité</label>
            <select id="gravite" v-model="risque.gravite"><option v-for="n in risques.niveaux" :key="n.cle" :value="n.cle">{{ n.libelle }}</option></select>
          </div>
          <div class="champ large"><label for="parade">Parade prévue</label><input id="parade" v-model="risque.parade" maxlength="200" placeholder="Salle de repli réservée à la mairie"></div>
          <div class="champ"><label for="porteur">Qui s'en occupe</label><input id="porteur" v-model="risque.responsable" maxlength="120"></div>
          <div class="champ">
            <label for="suivi">Suivi</label>
            <select id="suivi" v-model="risque.statut"><option v-for="x in risques.statuts" :key="x.cle" :value="x.cle">{{ x.libelle }}</option></select>
          </div>
        </div>
        <div class="boutons">
          <button type="submit" class="bouton" :disabled="envoi">Enregistrer</button>
          <button type="button" class="bouton bouton-discret" @click="editeRisque = null">Fermer</button>
          <BoutonSupprimer v-if="editeRisque !== 'nouveau'" :envoi="envoi" question="Retirer ce risque ?" @confirmer="supprimerRisque" />
        </div>
      </form>
      <p v-if="risques && !risques.risques.length" class="aide">Aucun risque noté. Ce qui peut empêcher une séance, un message mal compris, un lieu refusé : notez la parade avant d'en avoir besoin.</p>
      <div class="liste-cartes">
        <article v-for="r in risques?.risques ?? []" :key="r.id" class="carte ligne" :class="{ close: r.statut === 'clos' }">
          <header>
            <h4>{{ r.titre }}</h4>
            <span class="pastille" :class="{ 'pastille-accent': r.statut === 'ouvert', 'pastille-attente': r.statut === 'surveille', 'pastille-succes': r.statut === 'clos' }">{{ r.libelle_statut }}</span>
          </header>
          <p class="aide">Probabilité {{ r.libelle_probabilite.toLowerCase() }} · gravité {{ r.libelle_gravite.toLowerCase() }}<template v-if="r.responsable"> · {{ r.responsable }}</template></p>
          <p v-if="r.parade"><strong>Parade :</strong> {{ r.parade }}</p>
          <div v-if="modifiable" class="boutons"><button type="button" class="bouton bouton-discret" @click="editerRisque(r)">Modifier</button></div>
        </article>
      </div>
    </AccesRole>
  </section>
</template>

<style scoped>
h2 { margin: 0; }
.phase { margin: 1.4rem 0 0.5rem; font-size: 1.05rem; color: var(--primaire-fonce); }
.ligne h4 { margin: 0; font-size: 1.02rem; }
.close { background: var(--fond-doux); box-shadow: none; }
.risques { margin-top: 2rem; }
</style>
