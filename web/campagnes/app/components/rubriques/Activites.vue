<script setup lang="ts">
import type { Activite, Comptage, NatureActivite } from '~/types/campagnes'

// Activités : une séance avec le public, une formation des bénévoles, la création d'un contenu ou un
// direct en ligne. Où,
// quand, avec qui, combien de personnes prévues, puis combien observées, avec la preuve agrégée
// (feuille de comptage). Jamais de liste de participants.
const { reference, campagne, chargerCampagne } = useCampagne()
useSeoMeta({ title: 'Activités', robots: 'noindex' })
const { appeler } = useApiCampagnes()
const { quandPret, pilote } = useMoi()
const activites = ref<Activite[] | null>(null)
const erreur = ref('')
const message = ref('')
const envoi = ref(false)
const edite = ref<string | null>(null) // id, « nouvelle » ou rien

const STATUTS = [
  { cle: 'a_preparer', libelle: 'À préparer' }, { cle: 'confirmee', libelle: 'Confirmée' },
  { cle: 'realisee', libelle: 'Réalisée' }, { cle: 'reportee', libelle: 'Reportée' },
  { cle: 'annulee', libelle: 'Annulée' },
]
const NATURES = [
  { cle: 'terrain', libelle: 'Activité de terrain', aide: 'Causerie, stand, séance avec le public.' },
  { cle: 'formation', libelle: 'Formation des bénévoles', aide: 'Les bénévoles présents comptent comme formés dans le bilan.' },
  { cle: 'creation', libelle: 'Création de contenu', aide: 'Affiche, vidéo, texte, traduction : à préparer pour ce jour, de chez soi.' },
  { cle: 'direct', libelle: 'Direct en ligne', aide: 'Un direct sur une page ou un compte : notez le canal comme lieu.' },
]
// Ce que « prévu » et « observé » comptent, selon la nature.
const COMPTES = {
  terrain: { prevu: 'Participation prévue', observe: 'Participation observée', aide: 'Un total compté sur place, jamais une liste de personnes.' },
  formation: { prevu: 'Bénévoles attendus', observe: 'Bénévoles présents', aide: 'Le total de la feuille de présence.' },
  creation: { prevu: 'Contenus prévus', observe: 'Contenus remis', aide: 'Le nombre de contenus reçus par l\'équipe.' },
  direct: { prevu: 'Audience prévue', observe: 'Vues ou participations observées', aide: 'Le total affiché par le réseau à la fin du direct.' },
}
const VIDE = {
  titre: '', nature: 'terrain' as NatureActivite, jour: '', heure_debut: '', heure_fin: '', lieu: '', description: '', responsable: '',
  prevu: null as number | null, places: null as number | null, observe: null as Comptage, preuve: '', statut: 'a_preparer',
  partage_partenaire: false, autorisation: 'sans_objet', materiel: '', secours: '',
}
const AUTORISATIONS = [
  { cle: 'sans_objet', libelle: 'Pas d\'autorisation nécessaire' }, { cle: 'a_demander', libelle: 'À demander' },
  { cle: 'demandee', libelle: 'Demandée' }, { cle: 'obtenue', libelle: 'Obtenue' },
]
const fiche = reactive({ ...VIDE })

async function charger() {
  try {
    activites.value = await appeler<Activite[]>(`/api/v1/campagnes/${reference.value}/activites`)
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

function editer(a: Activite | null) {
  erreur.value = message.value = ''
  edite.value = a?.id ?? 'nouvelle'
  Object.assign(fiche, a
    ? {
        titre: a.titre, nature: a.nature, jour: a.jour ?? '', heure_debut: pourChampHeure(a.heure_debut),
        heure_fin: pourChampHeure(a.heure_fin), lieu: a.lieu, description: a.description, responsable: a.responsable, prevu: a.prevu, places: a.places,
        observe: a.observe, preuve: a.preuve, statut: a.statut, partage_partenaire: a.partage_partenaire,
        autorisation: a.autorisation, materiel: a.materiel, secours: a.secours,
      }
    : { ...VIDE, jour: campagne.value?.debut_le ?? '' })
}

/** Un champ nombre vidé rend « "" » : l'API attend rien. */
const entierOuRien = (n: number | null) => typeof n === 'number' && !Number.isNaN(n) ? n : null

async function enregistrer() {
  const courante = activites.value?.find(a => a.id === edite.value)
  const corps = {
    ...fiche,
    jour: fiche.jour || null, heure_debut: fiche.heure_debut || null, heure_fin: fiche.heure_fin || null,
    prevu: entierOuRien(fiche.prevu), places: entierOuRien(fiche.places),
    ...(courante ? { revision_attendue: courante.revision } : {}),
  }
  erreur.value = message.value = ''
  envoi.value = true
  try {
    const enregistree = courante
      ? await appeler<Activite>(`/api/v1/activites/${courante.id}`, { method: 'PATCH', body: corps })
      : await appeler<Activite>(`/api/v1/campagnes/${reference.value}/activites`, { method: 'POST', body: corps })
    message.value = `« ${enregistree.titre} » enregistrée.`
    edite.value = null
    await Promise.all([charger(), chargerCampagne()])
  } catch (e) {
    erreur.value = messageApi(e)
    if (estConflit(e)) {
      edite.value = null
      await charger()
    }
  } finally {
    envoi.value = false
  }
}

/** Une activité créée par erreur : possible tant qu'elle n'a ni mission ni comptage. */
async function supprimer() {
  const courante = activites.value?.find(a => a.id === edite.value)
  if (!courante) return
  erreur.value = message.value = ''
  envoi.value = true
  try {
    await appeler(`/api/v1/activites/${courante.id}`, { method: 'DELETE' })
    message.value = `« ${courante.titre} » supprimée.`
    edite.value = null
    await Promise.all([charger(), chargerCampagne()])
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    envoi.value = false
  }
}

quandPret(() => Promise.all([chargerCampagne(), charger()]), COORDINATION)
</script>

<template>
  <div class="rubrique">
    <AccesRole :roles="COORDINATION">
      <div class="entete-page">
        <button v-if="campagne?.ouverte && edite !== 'nouvelle'" type="button" class="bouton" @click="editer(null)">Ajouter une activité</button>
      </div>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>

      <form v-if="edite" class="carte fiche" @submit.prevent="enregistrer">
        <h3>{{ edite === 'nouvelle' ? 'Nouvelle activité' : fiche.titre }}</h3>
        <div class="grille-champs">
          <div class="champ large"><label for="titre">Titre</label><input id="titre" v-model="fiche.titre" required minlength="2" maxlength="200" placeholder="Causerie au lycée"></div>
          <div class="champ large">
            <label for="nature">Nature</label>
            <select id="nature" v-model="fiche.nature"><option v-for="n in NATURES" :key="n.cle" :value="n.cle">{{ n.libelle }}</option></select>
            <span class="aide">{{ NATURES.find(n => n.cle === fiche.nature)?.aide }}</span>
          </div>
          <div class="champ"><label for="jour">{{ fiche.nature === 'creation' ? 'À remettre le' : 'Jour' }}</label><ChampDate id="jour" v-model="fiche.jour" /></div>
          <div class="champ"><label for="debut">Début</label><input id="debut" v-model="fiche.heure_debut" type="time"></div>
          <div class="champ"><label for="fin">Fin</label><input id="fin" v-model="fiche.heure_fin" type="time"></div>
          <div class="champ large"><label for="lieu">{{ fiche.nature === 'direct' ? 'Canal du direct' : fiche.nature === 'creation' ? 'Lieu (facultatif)' : 'Lieu' }}</label><input id="lieu" v-model="fiche.lieu" maxlength="200" :placeholder="fiche.nature === 'direct' ? 'Page Facebook de la campagne' : 'Lycée de Lafiabougou'"></div>
          <div class="champ large">
            <label for="description">Ce que l'on y fera</label>
            <textarea id="description" v-model="fiche.description" maxlength="600" rows="3" placeholder="Accueillir les passants, remettre les dépliants, orienter vers le centre de santé." />
            <span class="aide">Lu dans le catalogue des missions.</span>
          </div>
          <div class="champ"><label for="responsable">Responsable sur place</label><input id="responsable" v-model="fiche.responsable" maxlength="120"></div>
          <div class="champ"><label for="prevu">{{ COMPTES[fiche.nature].prevu }}</label><input id="prevu" v-model.number="fiche.prevu" type="number" inputmode="numeric" min="0" max="1000000"></div>
          <div class="champ">
            <label for="places">Bénévoles cherchés</label>
            <input id="places" v-model.number="fiche.places" type="number" inputmode="numeric" min="1" max="500" placeholder="Aucun : je confie les missions">
            <span class="aide">Ils s'inscrivent eux-mêmes, jusqu'à ce nombre.</span>
          </div>
          <div class="champ">
            <label for="statut">État</label>
            <select id="statut" v-model="fiche.statut"><option v-for="s in STATUTS" :key="s.cle" :value="s.cle">{{ s.libelle }}</option></select>
          </div>
        </div>
        <div class="grille-champs">
          <ChampComptage v-model="fiche.observe" identifiant="observe" :libelle="COMPTES[fiche.nature].observe" :aide="COMPTES[fiche.nature].aide" />
          <div class="champ">
            <label for="preuve">Preuve du comptage</label>
            <input id="preuve" v-model="fiche.preuve" maxlength="200" placeholder="Feuille de comptage n° 1">
            <span class="aide">Où ce total est noté. Obligatoire avec un comptage.</span>
          </div>
        </div>
        <fieldset>
          <legend>Préparation</legend>
          <div class="grille-champs">
            <div class="champ">
              <label for="autorisation">Autorisation du lieu</label>
              <select id="autorisation" v-model="fiche.autorisation"><option v-for="x in AUTORISATIONS" :key="x.cle" :value="x.cle">{{ x.libelle }}</option></select>
            </div>
            <div class="champ"><label for="materiel">Matériel à emporter</label><input id="materiel" v-model="fiche.materiel" maxlength="200" placeholder="Mégaphone, 200 dépliants, 2 tables"></div>
            <div class="champ large"><label for="secours">Si tout change</label><input id="secours" v-model="fiche.secours" maxlength="200" placeholder="Repli : cour de la mairie ; prévenir le chef de quartier"></div>
          </div>
        </fieldset>
        <label v-if="pilote" class="case">
          <input v-model="fiche.partage_partenaire" type="checkbox">
          <span>Montrer cette activité aux partenaires (sans le responsable ni la preuve).</span>
        </label>
        <div class="boutons">
          <button type="submit" class="bouton" :disabled="envoi">Enregistrer</button>
          <button type="button" class="bouton bouton-discret" @click="edite = null">Fermer</button>
          <BoutonSupprimer v-if="edite !== 'nouvelle'" :envoi="envoi" question="Supprimer cette activité ?" @confirmer="supprimer" />
        </div>
      </form>

      <p v-if="activites && !activites.length" class="aide">Aucune activité. Il en faut une, avec son lieu, pour lancer une campagne de terrain.</p>
      <div class="liste-cartes">
        <article v-for="a in activites ?? []" :key="a.id" class="carte ligne">
          <header>
            <h3>{{ a.titre }}</h3>
            <span class="pastille" :class="{ 'pastille-succes': a.statut === 'realisee', 'pastille-attente': a.statut === 'a_preparer' || a.statut === 'reportee', 'pastille-danger': a.statut === 'annulee' }">{{ a.libelle_statut }}</span>
          </header>
          <p><template v-if="a.nature !== 'terrain'"><strong>{{ a.libelle_nature }}</strong> · </template>{{ jourLong(a.jour) }} {{ creneau(a.heure_debut, a.heure_fin) }}<template v-if="a.lieu"> · {{ a.lieu }}</template></p>
          <p class="aide">
            <template v-if="a.responsable">Responsable : {{ a.responsable }} · </template>
            Prévu : {{ a.prevu === null ? '–' : nombre(a.prevu) }} · Observé : {{ lireComptage(a.observe) }}
            <template v-if="a.places"> · {{ a.places }} bénévole{{ a.places > 1 ? 's' : '' }} cherché{{ a.places > 1 ? 's' : '' }}</template>
            <template v-if="a.preuve"> ({{ a.preuve }})</template>
            <template v-if="a.partage_partenaire"> · visible des partenaires</template>
          </p>
          <p v-if="a.autorisation !== 'sans_objet' || a.materiel || a.secours" class="aide">
            <template v-if="a.autorisation !== 'sans_objet'"><span :class="{ attention: a.autorisation !== 'obtenue' }">{{ a.libelle_autorisation }}</span><template v-if="a.materiel || a.secours"> · </template></template>
            <template v-if="a.materiel">Matériel : {{ a.materiel }}<template v-if="a.secours"> · </template></template>
            <template v-if="a.secours">Repli : {{ a.secours }}</template>
          </p>
          <div class="boutons">
            <button v-if="campagne?.ouverte" type="button" class="bouton bouton-discret" @click="editer(a)">Modifier, saisir le comptage</button>
            <NuxtLink v-if="a.statut !== 'annulee'" class="bouton bouton-discret" :to="adresseRubrique(reference, 'presences', { activite: a.id })">Équipe et présences</NuxtLink>
          </div>
        </article>
      </div>
    </AccesRole>
  </div>
</template>

<style scoped>
h2 { margin: 0; }
.attention { color: var(--danger); font-weight: 600; }
</style>
