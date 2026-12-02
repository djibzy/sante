<script setup lang="ts">
import type { Cellule, Comptage, Indicateur, TableauIndicateurs } from '~/types/campagnes'

// Les indicateurs de la campagne : ce qu'elle mesure, avec quelle définition, d'après quelle
// source, pour quelle cible, semaine par semaine. Certains se calculent sur ce que l'outil sait
// déjà ; les autres se saisissent. Toujours des totaux, jamais une personne ni un résultat.
const { reference, campagne, chargerCampagne, erreurCampagne } = useCampagne()
useSeoMeta({ title: 'Indicateurs', robots: 'noindex' })
const { appeler } = useApiCampagnes()
const { quandPret, pilote } = useMoi()
const tableau = ref<TableauIndicateurs | null>(null)
const erreur = ref('')
const message = ref('')
const envoi = ref(false)
const edite = ref<string | null>(null) // id, « nouveau » ou rien
const saisi = ref<string | null>(null) // l'indicateur dont on saisit les valeurs

const VIDE = {
  code: '', libelle: '', definition: '', source: '', niveau: 'realisations', calcul: '',
  cumul: 'somme', personnes: false, cible: null as number | null, partage_partenaire: false,
}
const fiche = reactive({ ...VIDE })
const valeurs = reactive<Record<number, Comptage>>({})

const definissable = computed(() => pilote.value && !!campagne.value?.ouverte && !tableau.value?.fige)
// Les valeurs se saisissent encore après la clôture, jusqu'à l'archivage.
const saisissable = computed(() => pilote.value && campagne.value?.cycle !== 'archivee' && !tableau.value?.fige)
const enSaisie = computed(() => tableau.value?.indicateurs.find(i => i.id === saisi.value) ?? null)
const avant = computed(() => (tableau.value?.indicateurs ?? []).some(i => i.valeurs['0']))
/** Les semaines affichées : celles de la campagne, puis celles d'après qui portent une valeur. */
const colonnes = computed(() => (tableau.value?.semaines ?? []).filter(s =>
  !s.apres || (tableau.value?.indicateurs ?? []).some(i => i.valeurs[String(s.numero)])))

const dire = (c: Cellule | undefined) => !c ? '' : c.valeur !== null ? nombre(c.valeur) : c.affichage
const propre = (v: number | null) => v === null || Number.isNaN(v) || (v as unknown) === '' ? null : v

async function charger() {
  try {
    tableau.value = await appeler<TableauIndicateurs>(`/api/v1/campagnes/${reference.value}/indicateurs`)
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

async function envoyer(action: () => Promise<TableauIndicateurs | void>, fait: string) {
  erreur.value = message.value = ''
  envoi.value = true
  try {
    const recu = await action()
    if (recu) tableau.value = recu
    message.value = fait
    edite.value = saisi.value = null
    if (!recu) await charger()
  } catch (e) {
    erreur.value = messageApi(e)
    if (estConflit(e)) {
      edite.value = saisi.value = null
      await charger()
    }
  } finally {
    envoi.value = false
  }
}

const proposer = () => envoyer(
  () => appeler<TableauIndicateurs>(`/api/v1/campagnes/${reference.value}/indicateurs/jeu-type`, { method: 'POST' }),
  'Indicateurs types proposés : corrigez les définitions et fixez les cibles.',
)

function editer(i: Indicateur | null) {
  erreur.value = message.value = ''
  saisi.value = null
  edite.value = i?.id ?? 'nouveau'
  Object.assign(fiche, i
    ? {
        code: i.code, libelle: i.libelle, definition: i.definition, source: i.source, niveau: i.niveau,
        calcul: i.calcul, cumul: i.cumul, personnes: i.personnes, cible: i.cible, partage_partenaire: i.partage_partenaire,
      }
    : VIDE)
}

function enregistrer() {
  const courant = tableau.value?.indicateurs.find(i => i.id === edite.value)
  const corps = { ...fiche, cible: propre(fiche.cible) }
  return envoyer(
    () => courant
      ? appeler<TableauIndicateurs>(`/api/v1/indicateurs/${courant.id}`, { method: 'PATCH', body: { ...corps, revision_attendue: courant.revision } })
      : appeler<TableauIndicateurs>(`/api/v1/campagnes/${reference.value}/indicateurs`, { method: 'POST', body: corps }),
    `« ${fiche.libelle} » enregistré.`,
  )
}

const supprimer = () => envoyer(
  () => appeler<void>(`/api/v1/indicateurs/${edite.value}`, { method: 'DELETE' }), 'Indicateur retiré, avec ses valeurs.',
)

/** La valeur d'une semaine telle qu'elle se saisit : un nombre, « moins de 5 », ou rien. */
const saisie = (c: Cellule | undefined): Comptage => !c ? null : c.valeur !== null ? c.valeur : c.affichage === PETIT ? PETIT : null

function saisir(i: Indicateur) {
  erreur.value = message.value = ''
  edite.value = null
  saisi.value = i.id
  for (const cle of Object.keys(valeurs)) delete valeurs[Number(cle)]
  for (const s of tableau.value?.semaines ?? []) valeurs[s.numero] = saisie(i.valeurs[String(s.numero)])
}

function enregistrerValeurs() {
  const i = enSaisie.value
  if (!i) return
  // Seulement ce qui a changé ; une semaine vidée efface sa valeur.
  const changees = (tableau.value?.semaines ?? [])
    .map(s => ({ semaine: s.numero, valeur: typeof valeurs[s.numero] === 'number' ? propre(valeurs[s.numero] as number) : valeurs[s.numero] ?? null }))
    .filter(v => v.valeur !== saisie(i.valeurs[String(v.semaine)]))
  if (!changees.length) {
    saisi.value = null
    return
  }
  return envoyer(
    () => appeler<TableauIndicateurs>(`/api/v1/indicateurs/${i.id}/valeurs`, { method: 'PUT', body: { valeurs: changees, revision_attendue: i.revision } }),
    `${changees.length} semaine${changees.length > 1 ? 's enregistrées' : ' enregistrée'} pour « ${i.libelle} ».`,
  )
}

quandPret(() => Promise.all([chargerCampagne(), charger()]), COORDINATION)
</script>

<template>
  <section class="conteneur">
    <AccesRole :roles="COORDINATION">
      <EnteteCampagne :campagne="campagne" :reference="reference" :erreur="erreurCampagne" />
      <div class="entete-page">
        <h2>Indicateurs</h2>
        <button v-if="definissable && edite !== 'nouveau'" type="button" class="bouton" @click="editer(null)">Ajouter un indicateur</button>
      </div>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>

      <template v-if="tableau">
        <p class="rappel">
          {{ tableau.regle }} Un indicateur qui compte des personnes s'écrit « {{ tableau.petit_nombre }} » de 0 à 4.
          <template v-if="tableau.fige"> Tableau figé avec le bilan : les données nominatives de la campagne sont effacées.</template>
        </p>
        <p v-if="!tableau.semaines.length" class="alerte alerte-info" role="note">
          Donnez ses dates à la campagne : les semaines se comptent depuis son début.
          <NuxtLink v-if="pilote" :to="`/campagnes/${reference}/cadrage`">Modifier le cadrage</NuxtLink>
        </p>

        <div v-if="!tableau.indicateurs.length" class="carte fiche">
          <p>Aucun indicateur. Le jeu type en propose sept : cinq se calculent seuls (publications diffusées, directs, séances, participations, bénévoles formés), deux se saisissent chaque semaine depuis les statistiques du compte officiel. Aucun n'est un indicateur de santé.</p>
          <div v-if="definissable" class="boutons"><button type="button" class="bouton bouton-secondaire" :disabled="envoi" @click="proposer">Proposer les indicateurs types</button></div>
        </div>

        <form v-if="edite" class="carte fiche" @submit.prevent="enregistrer">
          <h3>{{ edite === 'nouveau' ? 'Nouvel indicateur' : fiche.libelle }}</h3>
          <div class="grille-champs">
            <div class="champ"><label for="code">Code</label><input id="code" v-model="fiche.code" maxlength="8" placeholder="I8"></div>
            <div class="champ large"><label for="libelle">Indicateur</label><input id="libelle" v-model="fiche.libelle" required minlength="2" maxlength="200" placeholder="Portée du compte officiel"></div>
            <div class="champ large">
              <label for="definition">Définition</label>
              <input id="definition" v-model="fiche.definition" maxlength="200">
              <span class="aide">Ce qui est compté, précisément, pour que deux personnes comptent pareil.</span>
            </div>
            <div class="champ large"><label for="source">Source</label><input id="source" v-model="fiche.source" maxlength="200" placeholder="Statistiques de la page, relevées chaque lundi"></div>
            <div class="champ">
              <label for="niveau">Ce qu'il mesure</label>
              <select id="niveau" v-model="fiche.niveau"><option v-for="n in tableau.niveaux" :key="n.cle" :value="n.cle">{{ n.libelle }}</option></select>
              <span class="aide">Les moyens engagés, ce qui est fait, ce qui est produit, ce qui change.</span>
            </div>
            <div class="champ">
              <label for="calcul">Valeurs</label>
              <select id="calcul" v-model="fiche.calcul"><option v-for="c in tableau.calculs" :key="c.cle" :value="c.cle">{{ c.libelle }}</option></select>
            </div>
            <div v-if="!fiche.calcul" class="champ">
              <label for="cumul">Total</label>
              <select id="cumul" v-model="fiche.cumul">
                <option value="somme">La somme des semaines</option>
                <option value="dernier">La dernière valeur relevée</option>
              </select>
              <span class="aide">« Dernière valeur » : pour un compteur qui ne redescend pas (abonnés d'une page).</span>
            </div>
            <div class="champ"><label for="cible">Cible</label><input id="cible" v-model.number="fiche.cible" type="number" inputmode="numeric" min="0" max="1000000000000"></div>
          </div>
          <label v-if="!fiche.calcul" class="case">
            <input v-model="fiche.personnes" type="checkbox">
            <span>Cet indicateur compte des personnes : de 0 à 4, la valeur s'écrit « moins de 5 ».</span>
          </label>
          <label class="case">
            <input v-model="fiche.partage_partenaire" type="checkbox">
            <span>Montrer son total aux partenaires de la campagne, dans leur espace.</span>
          </label>
          <div class="boutons">
            <button type="submit" class="bouton" :disabled="envoi">Enregistrer</button>
            <button type="button" class="bouton bouton-discret" @click="edite = null">Fermer</button>
            <BoutonSupprimer v-if="edite !== 'nouveau'" :envoi="envoi" question="Retirer cet indicateur et ses valeurs ?" @confirmer="supprimer" />
          </div>
        </form>

        <form v-if="enSaisie" class="carte fiche" @submit.prevent="enregistrerValeurs">
          <h3>{{ enSaisie.code }} · {{ enSaisie.libelle }}</h3>
          <p class="aide">
            <template v-if="enSaisie.definition">{{ enSaisie.definition }} </template>
            <template v-if="enSaisie.source">Source : {{ enSaisie.source }}. </template>
            Une semaine vidée efface sa valeur.
          </p>
          <div class="grille-champs semaines">
            <template v-for="s in tableau.semaines" :key="s.numero">
              <ChampComptage
                v-if="enSaisie.personnes" v-model="valeurs[s.numero]" :identifiant="`semaine-${s.numero}`"
                :libelle="`${s.libelle} · du ${jourLong(s.debut)}`"
              />
              <div v-else class="champ">
                <label :for="`semaine-${s.numero}`">{{ s.libelle }} · du {{ jourLong(s.debut) }}</label>
                <input :id="`semaine-${s.numero}`" v-model.number="valeurs[s.numero]" type="number" inputmode="numeric" min="0" max="1000000000000">
              </div>
            </template>
          </div>
          <div class="boutons">
            <button type="submit" class="bouton" :disabled="envoi">Enregistrer les valeurs</button>
            <button type="button" class="bouton bouton-discret" @click="saisi = null">Fermer</button>
          </div>
        </form>

        <div v-if="tableau.indicateurs.length" class="tableau-defilant" tabindex="0" role="region" aria-label="Indicateurs par semaine">
          <table class="tableau">
            <caption class="visuellement-cache">Indicateurs de la campagne, par semaine</caption>
            <thead>
              <tr>
                <th scope="col">Indicateur</th>
                <th scope="col" class="nombre">Cible</th>
                <th scope="col" class="nombre">Total</th>
                <th v-if="avant" scope="col" class="nombre">Avant</th>
                <th v-for="s in colonnes" :key="s.numero" scope="col" class="nombre" :class="{ courante: s.numero === tableau.semaine_en_cours }" :title="`Du ${jourLong(s.debut)} au ${jourLong(s.fin)}`">{{ s.libelle }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="i in tableau.indicateurs" :key="i.id">
                <th scope="row">
                  <span class="code">{{ i.code }}</span> {{ i.libelle }}
                  <small>{{ i.libelle_niveau }} · {{ i.calcul ? 'calculé' : 'saisi' }}<template v-if="i.partage_partenaire"> · partagé</template><template v-if="i.sans_date"> · {{ i.sans_date }} sans date</template></small>
                  <span v-if="definissable || (saisissable && !i.calcul)" class="boutons actions">
                    <button v-if="saisissable && !i.calcul && tableau.semaines.length" type="button" class="bouton bouton-secondaire bouton-petit" @click="saisir(i)">Saisir</button>
                    <button v-if="definissable" type="button" class="bouton bouton-discret" @click="editer(i)">Définir</button>
                  </span>
                </th>
                <td class="nombre">{{ i.cible === null ? '–' : nombre(i.cible) }}</td>
                <td class="nombre total">{{ dire(i.total) }}<small v-if="i.atteint !== null">{{ i.atteint }} % de la cible</small></td>
                <td v-if="avant" class="nombre">{{ dire(i.valeurs['0']) }}</td>
                <td v-for="s in colonnes" :key="s.numero" class="nombre" :class="{ courante: s.numero === tableau.semaine_en_cours }">{{ dire(i.valeurs[String(s.numero)]) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <p v-if="tableau.indicateurs.length" class="aide">
          S1 commence le jour du début de la campagne. Un total qui contient « moins de 5 » se dit « au moins N ». Les participations ne sont pas des personnes différentes.
        </p>
      </template>
    </AccesRole>
  </section>
</template>

<style scoped>
h2 { margin: 0; }
th[scope=row] { font-weight: 600; min-width: 16rem; }
th small, td small { display: block; color: var(--texte-doux); font-weight: 400; }
.code { display: inline-block; min-width: 2.2em; color: var(--primaire-fonce); }
.actions { margin-top: 4px; gap: 4px; }
.total { font-weight: 700; }
.courante { background: var(--primaire-clair); }
.semaines { grid-template-columns: repeat(auto-fit, minmax(min(100%, 230px), 1fr)); }
</style>
