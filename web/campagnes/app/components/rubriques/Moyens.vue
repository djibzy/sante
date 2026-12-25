<script setup lang="ts">
import type { LigneBudget, Moyens, Partenariat, Structure } from '~/types/campagnes'

// L'espace Budget, les moyens de la campagne : son budget par poste (prévu, engagé, payé) et ses partenariats
// (demandé, promis, reçu, prochaine action, contrepartie). Des montants déclarés, en FCFA :
// l'outil ne paie rien et n'encaisse rien. Réservé au pilotage.
const { reference, campagne, chargerCampagne } = useCampagne()
useSeoMeta({ title: 'Budget', robots: 'noindex' })
const { appeler } = useApiCampagnes()
const { quandPret, ouvre } = useMoi()
const moyens = ref<Moyens | null>(null)
const structures = ref<Structure[]>([])
const erreur = ref('')
const message = ref('')
const envoi = ref(false)
const editePoste = ref<string | null>(null) // id, « nouveau » ou rien
const editeSoutien = ref<string | null>(null)

const POSTE_VIDE = { poste: '', categorie: 'autre', prevu: 0, engage: 0, paye: 0, note: '' }
const poste = reactive({ ...POSTE_VIDE })
const SOUTIEN_VIDE = {
  structure_id: '', nature: 'financier', objet: '', montant_demande: null as number | null,
  montant_promis: null as number | null, montant_recu: null as number | null, statut: 'a_contacter',
  prochaine_action: '', echeance: '', contrepartie: '', contrepartie_rendue: false,
}
const soutien = reactive({ ...SOUTIEN_VIDE })
const modifiable = computed(() => campagne.value?.cycle !== 'archivee')
const montant = (v: number | null) => v === null || Number.isNaN(v) || (v as unknown) === '' ? null : v

async function charger() {
  try {
    moyens.value = await appeler<Moyens>(`/api/v1/campagnes/${reference.value}/moyens`)
    structures.value = await appeler<Structure[]>('/api/v1/structures')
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
    editePoste.value = editeSoutien.value = null
  } catch (e) {
    erreur.value = messageApi(e)
    if (estConflit(e)) editePoste.value = editeSoutien.value = null
  } finally {
    envoi.value = false
    await charger()
  }
}

function editerPoste(l: LigneBudget | null) {
  erreur.value = message.value = ''
  editeSoutien.value = null
  editePoste.value = l?.id ?? 'nouveau'
  Object.assign(poste, l ? { poste: l.poste, categorie: l.categorie, prevu: l.prevu, engage: l.engage, paye: l.paye, note: l.note } : POSTE_VIDE)
}

function enregistrerPoste() {
  const courant = moyens.value?.budget.lignes.find(l => l.id === editePoste.value)
  const corps = { ...poste, prevu: montant(poste.prevu) ?? 0, engage: montant(poste.engage) ?? 0, paye: montant(poste.paye) ?? 0 }
  return envoyer(
    () => courant
      ? appeler(`/api/v1/budget/${courant.id}`, { method: 'PATCH', body: { ...corps, revision_attendue: courant.revision } })
      : appeler(`/api/v1/campagnes/${reference.value}/budget`, { method: 'POST', body: corps }),
    `« ${poste.poste} » enregistré.`,
  )
}

const supprimerPoste = () => envoyer(
  () => appeler(`/api/v1/budget/${editePoste.value}`, { method: 'DELETE' }), 'Poste retiré du budget.',
)

function editerSoutien(p: Partenariat | null) {
  erreur.value = message.value = ''
  editePoste.value = null
  editeSoutien.value = p?.id ?? 'nouveau'
  Object.assign(soutien, p
    ? {
        structure_id: p.structure_id, nature: p.nature, objet: p.objet, montant_demande: p.montant_demande,
        montant_promis: p.montant_promis, montant_recu: p.montant_recu, statut: p.statut,
        prochaine_action: p.prochaine_action, echeance: p.echeance ?? '', contrepartie: p.contrepartie,
        contrepartie_rendue: p.contrepartie_rendue,
      }
    : SOUTIEN_VIDE)
}

function enregistrerSoutien() {
  const courant = moyens.value?.partenariats.lignes.find(p => p.id === editeSoutien.value)
  const corps = {
    ...soutien, echeance: soutien.echeance || null, montant_demande: montant(soutien.montant_demande),
    montant_promis: montant(soutien.montant_promis), montant_recu: montant(soutien.montant_recu),
  }
  return envoyer(
    () => courant
      ? appeler(`/api/v1/partenariats/${courant.id}`, { method: 'PATCH', body: { ...corps, revision_attendue: courant.revision } })
      : appeler(`/api/v1/campagnes/${reference.value}/partenariats`, { method: 'POST', body: corps }),
    'Partenariat enregistré.',
  )
}

const supprimerSoutien = () => envoyer(
  () => appeler(`/api/v1/partenariats/${editeSoutien.value}`, { method: 'DELETE' }), 'Partenariat retiré.',
)

quandPret(() => Promise.all([chargerCampagne(), charger()]), PILOTAGE)
</script>

<template>
  <div class="rubrique">
    <AccesRole :roles="PILOTAGE">
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>

      <ATraiter espace="budget" />
      <template v-if="moyens">
        <p class="rappel">{{ moyens.note }}</p>
        <div class="tuiles">
          <div class="carte tuile"><span class="chiffre">{{ fcfa(moyens.financement.prevu) }}</span><span>prévus au budget</span></div>
          <div class="carte tuile"><span class="chiffre">{{ fcfa(moyens.financement.couvert) }}</span><span>couverts par les partenaires (promis ou reçus)</span></div>
          <div class="carte tuile" :class="{ alerte: moyens.financement.a_trouver > 0 }"><span class="chiffre">{{ fcfa(moyens.financement.a_trouver) }}</span><span>restent à trouver</span></div>
          <div class="carte tuile" :class="{ alerte: moyens.financement.solde < 0 }"><span class="chiffre">{{ fcfa(moyens.financement.solde) }}</span><span>en caisse : reçu ({{ fcfa(moyens.financement.recu) }}) moins payé ({{ fcfa(moyens.financement.paye) }})</span></div>
          <div v-if="moyens.financement.cout_par_participation.valeur !== null" class="carte tuile"><span class="chiffre">{{ fcfa(moyens.financement.cout_par_participation.valeur) }}</span><span>{{ moyens.financement.cout_par_participation.exact ? 'par participation sur le terrain' : 'au plus par participation sur le terrain' }}</span></div>
        </div>

        <div class="entete-page section">
          <h2>Dépenses</h2>
          <button v-if="modifiable && editePoste !== 'nouveau'" type="button" class="bouton" @click="editerPoste(null)">Ajouter un poste</button>
        </div>
        <form v-if="editePoste" class="carte fiche" @submit.prevent="enregistrerPoste">
          <h3>{{ editePoste === 'nouveau' ? 'Nouveau poste' : poste.poste }}</h3>
          <div class="grille-champs">
            <div class="champ large"><label for="poste">Poste</label><input id="poste" v-model="poste.poste" required minlength="2" maxlength="200" placeholder="Affiches et dépliants"></div>
            <div class="champ">
              <label for="categorie">Catégorie</label>
              <select id="categorie" v-model="poste.categorie"><option v-for="c in moyens.budget.categories" :key="c.cle" :value="c.cle">{{ c.libelle }}</option></select>
            </div>
            <div class="champ"><label for="prevu">Prévu (FCFA)</label><input id="prevu" v-model.number="poste.prevu" type="number" inputmode="numeric" min="0" step="1" required></div>
            <div class="champ"><label for="engage">Engagé (FCFA)</label><input id="engage" v-model.number="poste.engage" type="number" inputmode="numeric" min="0" step="1"><span class="aide">Commandé ou promis à un fournisseur.</span></div>
            <div class="champ"><label for="paye">Payé (FCFA)</label><input id="paye" v-model.number="poste.paye" type="number" inputmode="numeric" min="0" step="1"></div>
            <div class="champ large"><label for="note">Note</label><input id="note" v-model="poste.note" maxlength="200" placeholder="Devis de l'imprimeur du 20 novembre"></div>
          </div>
          <div class="boutons">
            <button type="submit" class="bouton" :disabled="envoi">Enregistrer</button>
            <button type="button" class="bouton bouton-discret" @click="editePoste = null">Fermer</button>
            <BoutonSupprimer v-if="editePoste !== 'nouveau'" :envoi="envoi" question="Retirer ce poste du budget ?" @confirmer="supprimerPoste" />
          </div>
        </form>
        <p v-if="!moyens.budget.lignes.length" class="aide">Aucun poste. Ajoutez ce que la campagne coûte : impression, déplacements, matériel, restauration, imprévus.</p>
        <div v-else class="tableau-defilant" tabindex="0" role="region" aria-label="Budget par poste">
          <table class="tableau">
            <caption class="visuellement-cache">Budget de la campagne, par poste, en FCFA</caption>
            <thead><tr><th scope="col">Poste</th><th scope="col" class="nombre">Prévu</th><th scope="col" class="nombre">Engagé</th><th scope="col" class="nombre">Payé</th><th scope="col"><span class="visuellement-cache">Modifier</span></th></tr></thead>
            <tbody>
              <tr v-for="l in moyens.budget.lignes" :key="l.id">
                <th scope="row">{{ l.poste }}<small>{{ l.libelle_categorie }}<template v-if="l.note"> · {{ l.note }}</template></small></th>
                <td class="nombre">{{ nombre(l.prevu) }}</td>
                <td class="nombre" :class="{ depasse: l.depasse }">{{ nombre(l.engage) }}<small v-if="l.depasse">dépasse le prévu</small></td>
                <td class="nombre">{{ nombre(l.paye) }}</td>
                <td><button v-if="modifiable" type="button" class="bouton bouton-discret" @click="editerPoste(l)">Modifier<span class="visuellement-cache"> {{ l.poste }}</span></button></td>
              </tr>
            </tbody>
            <tfoot>
              <tr>
                <th scope="row">Total</th>
                <td class="nombre">{{ nombre(moyens.budget.totaux.prevu) }}</td>
                <td class="nombre" :class="{ depasse: moyens.budget.totaux.depassement > 0 }">{{ nombre(moyens.budget.totaux.engage) }}</td>
                <td class="nombre">{{ nombre(moyens.budget.totaux.paye) }}</td>
                <td />
              </tr>
            </tfoot>
          </table>
        </div>
        <p v-if="moyens.budget.lignes.length" class="aide">Reste à engager : {{ fcfa(moyens.budget.totaux.reste_a_engager) }} · reste à payer : {{ fcfa(moyens.budget.totaux.reste_a_payer) }}.</p>

        <div id="partenaires" class="entete-page section">
          <h2>Partenariats</h2>
          <NuxtLink :to="{ path: '/structures', query: { campagne: reference } }" class="bouton bouton-discret">Structures</NuxtLink>
          <button v-if="modifiable && editeSoutien !== 'nouveau'" type="button" class="bouton" @click="editerSoutien(null)">Noter un partenariat</button>
        </div>
        <form v-if="editeSoutien" class="carte fiche" @submit.prevent="enregistrerSoutien">
          <h3>{{ editeSoutien === 'nouveau' ? 'Nouveau partenariat' : soutien.objet }}</h3>
          <div class="grille-champs">
            <div class="champ">
              <label for="structure">Structure</label>
              <select id="structure" v-model="soutien.structure_id" required>
                <option value="" disabled>Choisir…</option>
                <option v-for="s in structures" :key="s.id" :value="s.id">{{ s.nom }}</option>
              </select>
              <span class="aide"><NuxtLink to="/structures">Ajouter une structure</NuxtLink></span>
            </div>
            <div class="champ">
              <label for="nature">Soutien</label>
              <select id="nature" v-model="soutien.nature"><option v-for="n in moyens.partenariats.natures" :key="n.cle" :value="n.cle">{{ n.libelle }}</option></select>
            </div>
            <div class="champ large"><label for="objet">Ce qui est demandé</label><input id="objet" v-model="soutien.objet" required minlength="2" maxlength="200" placeholder="Impression de 500 affiches"></div>
            <div class="champ"><label for="demande">Demandé (FCFA)</label><input id="demande" v-model.number="soutien.montant_demande" type="number" inputmode="numeric" min="0" step="1"><span class="aide">Vide si le soutien ne se chiffre pas.</span></div>
            <div class="champ"><label for="promis">Promis (FCFA)</label><input id="promis" v-model.number="soutien.montant_promis" type="number" inputmode="numeric" min="0" step="1"></div>
            <div class="champ"><label for="recu">Reçu (FCFA)</label><input id="recu" v-model.number="soutien.montant_recu" type="number" inputmode="numeric" min="0" step="1"></div>
            <div class="champ">
              <label for="suivi">Où en est-on</label>
              <select id="suivi" v-model="soutien.statut"><option v-for="x in moyens.partenariats.statuts" :key="x.cle" :value="x.cle">{{ x.libelle }}</option></select>
            </div>
            <div class="champ large"><label for="prochaine">Prochaine action</label><input id="prochaine" v-model="soutien.prochaine_action" maxlength="200" placeholder="Rappeler le secrétaire général"></div>
            <div class="champ"><label for="echeance">Pour le</label><ChampDate id="echeance" v-model="soutien.echeance" /></div>
            <div class="champ large"><label for="contrepartie">Ce que la campagne lui doit</label><input id="contrepartie" v-model="soutien.contrepartie" maxlength="200" placeholder="Son logo sur les affiches, le rapport de fin de campagne"></div>
          </div>
          <label v-if="soutien.contrepartie" class="case"><input v-model="soutien.contrepartie_rendue" type="checkbox"><span>Cette contrepartie est rendue.</span></label>
          <div class="boutons">
            <button type="submit" class="bouton" :disabled="envoi">Enregistrer</button>
            <button type="button" class="bouton bouton-discret" @click="editeSoutien = null">Fermer</button>
            <BoutonSupprimer v-if="editeSoutien !== 'nouveau'" :envoi="envoi" question="Retirer ce partenariat ?" @confirmer="supprimerSoutien" />
          </div>
        </form>
        <p v-if="!moyens.partenariats.lignes.length" class="aide">Aucun partenariat. Notez qui vous sollicitez, ce qui est promis, ce qui est reçu, et ce que vous devez en retour. Le partenaire qui a un accès voit sa propre ligne dans son espace.</p>
        <p v-else class="aide">Demandé : {{ fcfa(moyens.partenariats.totaux.demande) }} · promis : {{ fcfa(moyens.partenariats.totaux.promis) }} · reçu : {{ fcfa(moyens.partenariats.totaux.recu) }} (hors soutiens refusés).</p>
        <div class="liste-cartes">
          <article v-for="p in moyens.partenariats.lignes" :key="p.id" class="carte ligne" :class="{ close: p.statut === 'refuse' || p.statut === 'clos' }">
            <header>
              <h3>{{ p.structure }}</h3>
              <span class="pastille" :class="{ 'pastille-succes': p.statut === 'recu' || p.statut === 'clos', 'pastille-danger': p.statut === 'refuse', 'pastille-attente': p.statut === 'a_contacter' || p.statut === 'demande' }">{{ p.libelle_statut }}</span>
            </header>
            <p>{{ p.libelle_nature }} : {{ p.objet }}</p>
            <p v-if="p.montant_demande !== null || p.montant_promis !== null || p.montant_recu !== null" class="aide">
              Demandé {{ fcfa(p.montant_demande) }} · promis {{ fcfa(p.montant_promis) }} · reçu {{ fcfa(p.montant_recu) }}
            </p>
            <p v-if="p.repondu_le" class="aide">{{ p.structure }} a répondu depuis son espace le {{ formaterDate(p.repondu_le) }}.</p>
            <p v-if="p.prochaine_action"><strong :class="{ retard: p.a_relancer }">{{ p.a_relancer ? 'À relancer' : 'Prochaine action' }} :</strong> {{ p.prochaine_action }}<template v-if="p.echeance"> (pour le {{ jourLong(p.echeance) }})</template></p>
            <p v-if="p.contrepartie" class="aide">En retour : {{ p.contrepartie }} · {{ p.contrepartie_rendue ? 'rendu' : 'à rendre' }}</p>
            <div v-if="modifiable" class="boutons"><button type="button" class="bouton bouton-discret" @click="editerSoutien(p)">Suivre</button></div>
          </article>
        </div>
      </template>
      <ul class="liens-rubriques">
        <li><NuxtLink to="/structures" class="carte"><strong>Structures</strong><span class="aide">Les organisations qui soutiennent, et leur contact.</span></NuxtLink></li>
        <li v-if="ouvre('resultats')"><NuxtLink :to="adresseRubrique(reference, 'bilan')" class="carte"><strong>Bilan détaillé</strong><span class="aide">Ce que l'argent a permis de faire.</span></NuxtLink></li>
      </ul>
    </AccesRole>
  </div>
</template>

<style scoped>
h2 { margin: 0; }
.section { margin-top: 1.6rem; }
.tuile .chiffre { font-size: 1.35rem; }
.tuile.alerte { border-color: var(--danger); }
th[scope=row] { font-weight: 600; }
th small, td small { display: block; color: var(--texte-doux); font-weight: 400; }
.depasse { color: var(--danger); font-weight: 700; }
tfoot th, tfoot td { font-weight: 700; border-top: 2px solid var(--bordure); }
.close { background: var(--fond-doux); box-shadow: none; }
.retard { color: var(--danger); }
</style>
