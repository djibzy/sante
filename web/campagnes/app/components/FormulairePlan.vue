<script setup lang="ts">
import type { ContenuValide, Plan, Referentiel } from '~/types/campagnes'

// Le plan d'un jour : les publications proposées aux bénévoles, par réseau et par format, chacune
// avec un contenu dont le texte est validé. Un plan par jour ; une offre par réseau et format.
interface OffreSaisie {
  id?: string
  titre: string
  reseau: string
  format: string
  consignes: string
  contenu: string // « identifiant|version »
  lien_ressource: string
}

const props = defineProps<{
  plan: Plan | null
  // Copie : un nouveau plan qui reprend les offres de ce plan, pour le jour `jourPropose`.
  modele?: Plan | null
  jourPropose?: string | null
  referentiel: Referentiel
  contenus: ContenuValide[]
  debut: string | null
  fin: string | null
  envoi: boolean
}>()
const emit = defineEmits<{ enregistrer: [corps: Record<string, unknown>]; fermer: [] }>()

const cle = (id: string, version: number) => `${id}|${version}`
const offreVide = (): OffreSaisie => ({
  titre: '', reseau: '', format: '', consignes: '', lien_ressource: '',
  contenu: props.contenus.length === 1 ? cle(props.contenus[0]!.id, props.contenus[0]!.version) : '',
})
const source = props.plan ?? props.modele ?? null
const copie = !props.plan && !!props.modele
const fiche = reactive({
  jour: props.plan?.jour ?? props.jourPropose ?? (props.debut && props.debut > aujourdHui() ? props.debut : aujourdHui()),
  multiple: source?.mode_choix === 'multiple',
  max_choix: source?.max_choix ?? 1,
  statut: props.plan?.statut ?? 'brouillon',
  // « AAAA-MM-JJTHH:MM », à l'heure du Mali (UTC) ; vides : dès la publication, jusqu'à 22 h le
  // dernier jour, et des preuves acceptées jusqu'au lendemain à 10 h.
  ouvre_le: copie ? '' : (props.plan?.ouvre_le ?? '').slice(0, 16),
  ferme_le: copie ? '' : (props.plan?.ferme_le ?? '').slice(0, 16),
  rapports: copie ? '' : (props.plan?.rapports_choisis ?? '').slice(0, 16),
  // Dernier jour d'une mission de longue durée ; vide : un seul jour.
  fin: copie ? '' : (props.plan?.fin ?? ''),
  offres: (source?.offres ?? []).map((o): OffreSaisie => ({
    ...(copie ? {} : { id: o.id }), titre: o.titre, reseau: o.reseau, format: o.format, consignes: o.consignes,
    contenu: cle(o.contenu_id ?? '', o.contenu_version ?? 0), lien_ressource: o.lien_ressource,
  })),
})
if (!fiche.offres.length) fiche.offres.push(offreVide())

// Dans une copie, le contenu prévu pour le jour choisi (dans « Contenus ») remplace celui du
// modèle sur toutes les offres, avec son lien ; sinon le contenu se choisit ci-dessous.
const contenuDuJour = computed(() => {
  const prevus = props.contenus.filter(c => c.prevu_le === fiche.jour)
  return prevus.length === 1 ? prevus[0]! : null
})
function appliquerContenuDuJour() {
  const c = contenuDuJour.value
  for (const o of fiche.offres) {
    o.contenu = c ? cle(c.id, c.version) : ''
    o.lien_ressource = c?.lien ?? ''
  }
}
if (copie) {
  appliquerContenuDuJour()
  watch(() => fiche.jour, appliquerContenuDuJour)
}
const toutContenu = ref('')
function memeContenuPartout() {
  const c = props.contenus.find(x => cle(x.id, x.version) === toutContenu.value)
  if (!c) return
  for (const o of fiche.offres) {
    o.contenu = toutContenu.value
    if (c.lien) o.lien_ressource = c.lien
  }
}

// Les contenus validés, plus ceux que citent déjà les offres (une version peut attendre sa revalidation).
const choixContenus = computed(() => {
  const choix = props.contenus.map(c => ({ valeur: cle(c.id, c.version), libelle: `${c.titre} (version ${c.version})` }))
  for (const o of props.plan?.offres ?? []) {
    const valeur = cle(o.contenu_id ?? '', o.contenu_version ?? 0)
    if (!choix.some(c => c.valeur === valeur)) {
      choix.push({ valeur, libelle: `${o.contenu_titre} (version ${o.contenu_version}, à revalider)` })
    }
  }
  return choix
})
const formats = (reseau: string) => Object.keys(props.referentiel.reseaux.find(r => r.cle === reseau)?.formats ?? {})

function choisirReseau(offre: OffreSaisie) {
  const possibles = formats(offre.reseau)
  if (!possibles.includes(offre.format)) offre.format = possibles[0] ?? ''
  const nom = props.referentiel.reseaux.find(r => r.cle === offre.reseau)?.nom ?? ''
  if (!offre.titre || offre.titre.startsWith('Publier sur ')) offre.titre = `Publier sur ${nom}`
}

function envoyer() {
  emit('enregistrer', {
    jour: fiche.jour,
    fin: fiche.fin && fiche.fin > fiche.jour ? fiche.fin : null,
    mode_choix: fiche.multiple ? 'multiple' : 'unique',
    max_choix: fiche.multiple ? fiche.max_choix : 1,
    statut: fiche.statut,
    ouvre_le: fiche.ouvre_le || null,
    ferme_le: fiche.ferme_le || null,
    rapports_jusquau: fiche.rapports || null,
    offres: fiche.offres.map((o) => {
      const [contenu_id, version] = o.contenu.split('|')
      return {
        ...(o.id ? { id: o.id } : {}), titre: o.titre, reseau: o.reseau, format: o.format,
        consignes: o.consignes, lien_ressource: o.lien_ressource, contenu_id, contenu_version: Number(version),
      }
    }),
    ...(props.plan ? { revision_attendue: props.plan.revision } : {}),
  })
}
</script>

<template>
  <form class="carte fiche" @submit.prevent="envoyer">
    <h3>{{ plan ? `Plan du ${jourLong(plan.jour)}` : copie ? `Copie du plan du ${jourLong(modele!.jour)}` : 'Nouveau plan' }}</h3>
    <p v-if="copie" class="aide">
      Mêmes réseaux, formats et consignes. Choisissez le jour : le contenu prévu ce jour-là dans « Textes et versions » est repris
      sur chaque offre<template v-if="!contenuDuJour"> (aucun contenu validé n'est prévu ce jour : choisissez-le ci-dessous)</template>.
    </p>
    <p v-if="!contenus.length" class="alerte alerte-info" role="note">
      Aucun contenu validé : un plan ne se publie qu'avec des textes validés. Passez par « Textes et versions ».
    </p>
    <div class="grille-champs">
      <div class="champ">
        <label for="plan-jour">Jour de publication</label>
        <ChampDate id="plan-jour" v-model="fiche.jour" required :min="debut ?? undefined" :max="fin ?? undefined" />
      </div>
      <div class="champ">
        <label for="plan-fin">Jusqu'au (longue durée, facultatif)</label>
        <ChampDate id="plan-fin" v-model="fiche.fin" :min="fiche.jour" :max="fin ?? undefined" />
      </div>
      <div class="champ">
        <label for="plan-statut">État</label>
        <select id="plan-statut" v-model="fiche.statut">
          <option value="brouillon">Brouillon (invisible des bénévoles)</option>
          <option value="publie">Publié (les bénévoles choisissent)</option>
          <option value="ferme">Fermé (plus de nouveau choix)</option>
        </select>
      </div>
    </div>
    <fieldset class="programmation">
      <legend>Programmation (facultatif, heure du Mali)</legend>
      <p class="aide">
        Publiez le plan à l'avance : les bénévoles ne le voient qu'à partir de l'heure d'ouverture, et ne peuvent plus
        choisir à partir de l'heure de fermeture. Sans heure, le plan s'ouvre dès sa publication et ne prend plus de choix
        à {{ heureCourte(HEURE_FERMETURE) }}, son dernier jour. D'habitude, une mission ouvre à {{ heureCourte(HEURE_OUVERTURE) }}.
      </p>
      <div class="grille-champs">
        <div class="champ">
          <label for="plan-ouvre">Ouverture</label>
          <input id="plan-ouvre" v-model="fiche.ouvre_le" type="datetime-local" :max="`${fiche.jour}T23:59`">
        </div>
        <div class="champ">
          <label for="plan-ferme">Fermeture</label>
          <input id="plan-ferme" v-model="fiche.ferme_le" type="datetime-local" :min="fiche.ouvre_le || `${fiche.jour}T00:00`">
        </div>
        <div class="champ">
          <label for="plan-rapports">Rapports acceptés jusqu'au</label>
          <input id="plan-rapports" v-model="fiche.rapports" type="datetime-local" :min="`${fiche.jour}T00:00`" aria-describedby="plan-rapports-aide">
          <span id="plan-rapports-aide" class="aide">Jusqu'à cette heure, les bénévoles envoient leurs preuves. Vide : le lendemain du dernier jour, à {{ heureCourte(HEURE_FIN_RAPPORTS) }}, juste avant l'ouverture de la mission suivante.</span>
        </div>
      </div>
    </fieldset>
    <label class="case">
      <input v-model="fiche.multiple" type="checkbox">
      <span>Un bénévole peut prendre plusieurs offres ce jour-là.</span>
    </label>
    <div v-if="fiche.multiple" class="champ court">
      <label for="plan-max">Nombre d'offres au plus par bénévole</label>
      <input id="plan-max" v-model.number="fiche.max_choix" type="number" inputmode="numeric" min="1" :max="Math.min(7, fiche.offres.length)" required>
    </div>

    <div v-if="fiche.offres.length > 1 && choixContenus.length" class="champ">
      <label for="plan-tout-contenu">Le même contenu pour toutes les offres</label>
      <select id="plan-tout-contenu" v-model="toutContenu" @change="memeContenuPartout">
        <option value="">Choisir…</option>
        <option v-for="c in choixContenus" :key="c.valeur" :value="c.valeur">{{ c.libelle }}</option>
      </select>
    </div>

    <fieldset v-for="(o, i) in fiche.offres" :key="i" class="offre">
      <legend>Offre {{ i + 1 }}</legend>
      <div class="grille-champs">
        <div class="champ">
          <label :for="`reseau-${i}`">Réseau</label>
          <select :id="`reseau-${i}`" v-model="o.reseau" required @change="choisirReseau(o)">
            <option value="" disabled>Choisir…</option>
            <option v-for="r in referentiel.reseaux" :key="r.cle" :value="r.cle">{{ r.nom }}</option>
          </select>
        </div>
        <div class="champ">
          <label :for="`format-${i}`">Format</label>
          <select :id="`format-${i}`" v-model="o.format" required :disabled="!o.reseau">
            <option v-for="f in formats(o.reseau)" :key="f" :value="f">{{ referentiel.formats[f] ?? f }}</option>
          </select>
        </div>
        <div class="champ large">
          <label :for="`contenu-${i}`">Contenu à publier</label>
          <select :id="`contenu-${i}`" v-model="o.contenu" required>
            <option value="" disabled>Choisir…</option>
            <option v-for="c in choixContenus" :key="c.valeur" :value="c.valeur">{{ c.libelle }}</option>
          </select>
        </div>
        <div class="champ large">
          <label :for="`titre-offre-${i}`">Titre de la mission</label>
          <input :id="`titre-offre-${i}`" v-model="o.titre" required minlength="2" maxlength="200">
        </div>
        <div class="champ large">
          <label :for="`consignes-${i}`">Consignes</label>
          <input :id="`consignes-${i}`" v-model="o.consignes" maxlength="200" placeholder="Publiez le visuel avec le texte validé, sans le modifier.">
        </div>
        <div class="champ large">
          <label :for="`ressource-${i}`">Lien public du visuel ou de la vidéo</label>
          <input :id="`ressource-${i}`" v-model="o.lien_ressource" type="url" maxlength="1500" placeholder="https://…">
        </div>
      </div>
      <button v-if="fiche.offres.length > 1" type="button" class="bouton bouton-discret" @click="fiche.offres.splice(i, 1)">Retirer cette offre</button>
    </fieldset>
    <div class="boutons">
      <button v-if="fiche.offres.length < 14" type="button" class="bouton bouton-secondaire bouton-petit" @click="fiche.offres.push(offreVide())">Ajouter une offre</button>
    </div>
    <div class="boutons">
      <button type="submit" class="bouton" :disabled="envoi">Enregistrer le plan</button>
      <button type="button" class="bouton bouton-discret" @click="emit('fermer')">Fermer</button>
    </div>
  </form>
</template>

<style scoped>
.offre { border-top: 1px dashed var(--bordure); padding-top: 12px; margin-top: 4px; }
.offre legend { float: left; width: 100%; margin-bottom: 8px; }
.offre .grille-champs { clear: both; }
.court { max-width: 320px; }
</style>
