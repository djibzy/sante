<script setup lang="ts">
import type { Activite, Comptage } from '~/types/campagnes'

// Activités de terrain : où, quand, avec qui, combien de personnes prévues, puis combien
// observées, avec la preuve agrégée (feuille de comptage). Jamais de liste de participants.
const { reference, campagne, chargerCampagne, erreurCampagne } = useCampagne()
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
const VIDE = {
  titre: '', jour: '', heure_debut: '', heure_fin: '', lieu: '', responsable: '',
  prevu: null as number | null, observe: null as Comptage, preuve: '', statut: 'a_preparer',
  partage_partenaire: false,
}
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
        titre: a.titre, jour: a.jour ?? '', heure_debut: pourChampHeure(a.heure_debut),
        heure_fin: pourChampHeure(a.heure_fin), lieu: a.lieu, responsable: a.responsable, prevu: a.prevu,
        observe: a.observe, preuve: a.preuve, statut: a.statut, partage_partenaire: a.partage_partenaire,
      }
    : { ...VIDE, jour: campagne.value?.debut_le ?? '' })
}

async function enregistrer() {
  const courante = activites.value?.find(a => a.id === edite.value)
  const corps = {
    ...fiche,
    jour: fiche.jour || null, heure_debut: fiche.heure_debut || null, heure_fin: fiche.heure_fin || null,
    prevu: fiche.prevu === null || Number.isNaN(fiche.prevu) || (fiche.prevu as unknown) === '' ? null : fiche.prevu,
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
  <section class="conteneur">
    <AccesRole :roles="COORDINATION">
      <EnteteCampagne :campagne="campagne" :reference="reference" :erreur="erreurCampagne" />
      <div class="entete-page">
        <h2>Activités de terrain</h2>
        <button v-if="campagne?.ouverte && edite !== 'nouvelle'" type="button" class="bouton" @click="editer(null)">Ajouter une activité</button>
      </div>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>

      <form v-if="edite" class="carte fiche" @submit.prevent="enregistrer">
        <h3>{{ edite === 'nouvelle' ? 'Nouvelle activité' : fiche.titre }}</h3>
        <div class="grille-champs">
          <div class="champ large"><label for="titre">Titre</label><input id="titre" v-model="fiche.titre" required minlength="2" maxlength="200" placeholder="Causerie au lycée"></div>
          <div class="champ"><label for="jour">Jour</label><input id="jour" v-model="fiche.jour" type="date"></div>
          <div class="champ"><label for="debut">Début</label><input id="debut" v-model="fiche.heure_debut" type="time"></div>
          <div class="champ"><label for="fin">Fin</label><input id="fin" v-model="fiche.heure_fin" type="time"></div>
          <div class="champ large"><label for="lieu">Lieu</label><input id="lieu" v-model="fiche.lieu" maxlength="200" placeholder="Lycée de Lafiabougou"></div>
          <div class="champ"><label for="responsable">Responsable sur place</label><input id="responsable" v-model="fiche.responsable" maxlength="120"></div>
          <div class="champ"><label for="prevu">Participation prévue</label><input id="prevu" v-model.number="fiche.prevu" type="number" inputmode="numeric" min="0" max="1000000"></div>
          <div class="champ">
            <label for="statut">État</label>
            <select id="statut" v-model="fiche.statut"><option v-for="s in STATUTS" :key="s.cle" :value="s.cle">{{ s.libelle }}</option></select>
          </div>
        </div>
        <div class="grille-champs">
          <ChampComptage v-model="fiche.observe" identifiant="observe" libelle="Participation observée" aide="Un total compté sur place, jamais une liste de personnes." />
          <div class="champ">
            <label for="preuve">Preuve du comptage</label>
            <input id="preuve" v-model="fiche.preuve" maxlength="200" placeholder="Feuille de comptage n° 1">
            <span class="aide">Où ce total est noté. Obligatoire avec un comptage.</span>
          </div>
        </div>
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

      <p v-if="activites && !activites.length" class="aide">Aucune activité. Une campagne de terrain a besoin d'au moins une activité avec son lieu pour être lancée.</p>
      <div class="liste-cartes">
        <article v-for="a in activites ?? []" :key="a.id" class="carte ligne">
          <header>
            <h3>{{ a.titre }}</h3>
            <span class="pastille" :class="{ 'pastille-succes': a.statut === 'realisee', 'pastille-attente': a.statut === 'a_preparer' || a.statut === 'reportee', 'pastille-danger': a.statut === 'annulee' }">{{ a.libelle_statut }}</span>
          </header>
          <p>{{ jourLong(a.jour) }} {{ creneau(a.heure_debut, a.heure_fin) }}<template v-if="a.lieu"> · {{ a.lieu }}</template></p>
          <p class="aide">
            <template v-if="a.responsable">Responsable : {{ a.responsable }} · </template>
            Prévu : {{ a.prevu === null ? '–' : nombre(a.prevu) }} · Observé : {{ lireComptage(a.observe) }}
            <template v-if="a.preuve"> ({{ a.preuve }})</template>
            <template v-if="a.partage_partenaire"> · visible des partenaires</template>
          </p>
          <div v-if="campagne?.ouverte" class="boutons">
            <button type="button" class="bouton bouton-discret" @click="editer(a)">Modifier, saisir le comptage</button>
          </div>
        </article>
      </div>
    </AccesRole>
  </section>
</template>

<style scoped>
h2 { margin: 0; }
</style>
