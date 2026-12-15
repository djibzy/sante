<script setup lang="ts">
import type { Contenu } from '~/types/campagnes'

// Contenus de la campagne : le texte que les bénévoles publieront. Il n'est remis qu'après
// validation de sa version par la direction (et par le professionnel désigné si la campagne
// l'exige). Corriger le texte crée une nouvelle version, à faire valider de nouveau.
const { reference, campagne, chargerCampagne, erreurCampagne } = useCampagne()
useSeoMeta({ title: 'Textes et versions', robots: 'noindex' })
const { appeler } = useApiCampagnes()
const { quandPret } = useMoi()
const contenus = ref<Contenu[] | null>(null)
const erreur = ref('')
const message = ref('')
const envoi = ref(false)
const edite = ref<string | null>(null) // id, « nouveau » ou rien
const valide = ref<string | null>(null) // id du contenu en cours de validation

const STATUTS = [
  { cle: 'idee', libelle: 'Idée' }, { cle: 'script', libelle: 'Script' },
  { cle: 'a_valider', libelle: 'À valider' }, { cle: 'pret', libelle: 'Prêt' },
  { cle: 'publie', libelle: 'Publié' },
]
const VIDE = {
  titre: '', format: '', canal: '', statut: 'idee', texte_publication: '', mots_cles: '', lien: '',
  prevu_le: '', publie_le: '', pretest: '',
}
const fiche = reactive({ ...VIDE })
const accord = reactive({ valide_direction: true, valide_medical: false, relecteur: '', reference: '' })
const courant = computed(() => contenus.value?.find(c => c.id === edite.value) ?? null)
const texteChange = computed(() => !!courant.value && (
  courant.value.texte_publication !== fiche.texte_publication || courant.value.titre !== fiche.titre
  || courant.value.mots_cles !== fiche.mots_cles
  || courant.value.format !== fiche.format || courant.value.canal !== fiche.canal
))

async function charger() {
  try {
    contenus.value = await appeler<Contenu[]>(`/api/v1/campagnes/${reference.value}/contenus`)
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

// Le calendrier des publications : dans l'ordre des jours prévus, ce qui n'a pas de date à la fin.
const calendrier = computed(() => [...(contenus.value ?? [])].sort((a, b) =>
  (a.prevu_le ?? a.publie_le ?? '9999').localeCompare(b.prevu_le ?? b.publie_le ?? '9999')))
const enRetard = (c: Contenu) => !!c.prevu_le && c.statut !== 'publie' && c.prevu_le < aujourdHui()

function editer(c: Contenu | null) {
  erreur.value = message.value = ''
  valide.value = null
  edite.value = c?.id ?? 'nouveau'
  Object.assign(fiche, c
    ? {
        titre: c.titre, format: c.format, canal: c.canal, statut: c.statut, texte_publication: c.texte_publication,
        mots_cles: c.mots_cles,
        lien: c.lien, prevu_le: c.prevu_le ?? '', publie_le: c.publie_le ?? '', pretest: c.pretest,
      }
    : VIDE)
}

function ouvrirValidation(c: Contenu) {
  erreur.value = message.value = ''
  edite.value = null
  valide.value = c.id
  Object.assign(accord, {
    valide_direction: true, valide_medical: c.valide_medical, relecteur: c.relecteur,
    reference: c.reference,
  })
}

/** Un contenu créé par erreur : possible tant qu'aucun plan ne le cite et qu'il n'est pas publié. */
async function supprimer() {
  const courant = contenus.value?.find(c => c.id === edite.value)
  if (!courant) return
  erreur.value = message.value = ''
  envoi.value = true
  try {
    await appeler(`/api/v1/contenus/${courant.id}`, { method: 'DELETE' })
    message.value = `« ${courant.titre} » supprimé.`
    edite.value = null
    await charger()
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    envoi.value = false
  }
}

async function envoyer(action: () => Promise<Contenu>, fait: (c: Contenu) => string) {
  erreur.value = message.value = ''
  envoi.value = true
  try {
    message.value = fait(await action())
    edite.value = valide.value = null
    await charger()
  } catch (e) {
    erreur.value = messageApi(e)
    if (estConflit(e)) {
      edite.value = valide.value = null
      await charger()
    }
  } finally {
    envoi.value = false
  }
}

/** Le corps envoyé : une date vide devient « rien » ; le jour de diffusion ne vaut que publié. */
const corps = () => ({
  ...fiche, prevu_le: fiche.prevu_le || null,
  publie_le: fiche.statut === 'publie' ? fiche.publie_le || null : null,
})

const enregistrer = () => envoyer(
  () => courant.value
    ? appeler<Contenu>(`/api/v1/contenus/${courant.value.id}`, { method: 'PATCH', body: { ...corps(), revision_attendue: courant.value.revision } })
    : appeler<Contenu>(`/api/v1/campagnes/${reference.value}/contenus`, { method: 'POST', body: corps() }),
  c => `« ${c.titre} » enregistré${c.approuve ? '' : ' : cette version reste à valider'}.`,
)

const valider = (c: Contenu) => envoyer(
  () => appeler<Contenu>(`/api/v1/contenus/${c.id}/validation`, { method: 'POST', body: { ...accord, revision_attendue: c.revision } }),
  v => `« ${v.titre} », version ${v.version} : validée.`,
)

const rouvrir = (c: Contenu) => envoyer(
  () => appeler<Contenu>(`/api/v1/contenus/${c.id}/validation`, { method: 'POST', body: { valide_direction: false, revision_attendue: c.revision } }),
  v => `« ${v.titre} » : validation retirée. Le texte n'est plus remis aux bénévoles.`,
)

quandPret(() => Promise.all([chargerCampagne(), charger()]), PILOTAGE)
</script>

<template>
  <section class="conteneur">
    <AccesRole :roles="PILOTAGE">
      <EnteteCampagne :campagne="campagne" :reference="reference" :erreur="erreurCampagne" />
      <div class="entete-page">
        <h2>Textes et versions</h2>
        <button v-if="campagne?.ouverte && edite !== 'nouveau'" type="button" class="bouton" @click="editer(null)">Ajouter un contenu</button>
      </div>
      <p class="rappel">Un bénévole ne reçoit que le texte d'une version validée. Les supports (visuel, vidéo) se partagent par un lien public. Les contenus sont rangés dans l'ordre de leur jour prévu : c'est le calendrier des publications.</p>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>

      <form v-if="edite" class="carte fiche" @submit.prevent="enregistrer">
        <h3>{{ edite === 'nouveau' ? 'Nouveau contenu' : fiche.titre }}</h3>
        <div class="grille-champs">
          <div class="champ large"><label for="titre">Titre</label><input id="titre" v-model="fiche.titre" required minlength="2" maxlength="200" placeholder="Où se faire dépister"></div>
          <div class="champ"><label for="format">Format</label><input id="format" v-model="fiche.format" maxlength="40" placeholder="Visuel, vidéo, audio"></div>
          <div class="champ"><label for="canal">Canal</label><input id="canal" v-model="fiche.canal" maxlength="100" placeholder="Facebook"></div>
          <div class="champ large">
            <label for="texte">Texte de publication</label>
            <textarea id="texte" v-model="fiche.texte_publication" maxlength="200" rows="3" />
            <span class="aide">{{ fiche.texte_publication.length }} / 200 caractères. Le texte exact que les bénévoles publieront.</span>
          </div>
          <div class="champ large">
            <label for="mots-cles">Mots-clés et mots-dièse</label>
            <input id="mots-cles" v-model="fiche.mots_cles" maxlength="200" placeholder="#ParlonsVIH #Bamako #Dépistage">
            <span class="aide">Publiés avec le texte, comme les tags d'une vidéo. La vidéo ou le visuel se joint à ce contenu dans « Fichiers ».</span>
          </div>
          <div class="champ large">
            <label for="lien">Lien public du support ou de la publication</label>
            <input id="lien" v-model="fiche.lien" type="url" maxlength="1500" placeholder="https://…">
          </div>
          <div class="champ">
            <label for="statut">État</label>
            <select id="statut" v-model="fiche.statut"><option v-for="s in STATUTS" :key="s.cle" :value="s.cle">{{ s.libelle }}</option></select>
            <span class="aide">« Prêt » et « Publié » demandent une version validée.</span>
          </div>
          <div class="champ">
            <label for="prevu">Jour prévu de publication</label>
            <ChampDate id="prevu" v-model="fiche.prevu_le" />
          </div>
          <div v-if="fiche.statut === 'publie'" class="champ">
            <label for="publie">Jour de diffusion</label>
            <ChampDate id="publie" v-model="fiche.publie_le" :max="aujourdHui()" />
            <span class="aide">Vide : aujourd'hui.</span>
          </div>
          <div class="champ large">
            <label for="pretest">Pré-test</label>
            <input id="pretest" v-model="fiche.pretest" maxlength="200" placeholder="Essayé le 20 novembre auprès de 8 jeunes : « sérologie » remplacé par « test »">
            <span class="aide">Auprès de qui le message a été essayé, et ce qui a changé. Jamais le nom ni la situation d'une personne.</span>
          </div>
        </div>
        <p v-if="texteChange && courant?.approuve" class="alerte alerte-info" role="note">
          Vous modifiez un texte validé : ce sera une nouvelle version, à faire valider de nouveau. D'ici là, il n'est plus remis aux bénévoles.
        </p>
        <div class="boutons">
          <button type="submit" class="bouton" :disabled="envoi">Enregistrer</button>
          <button type="button" class="bouton bouton-discret" @click="edite = null">Fermer</button>
          <BoutonSupprimer v-if="edite !== 'nouveau'" :envoi="envoi" question="Supprimer ce contenu ?" @confirmer="supprimer" />
        </div>
      </form>

      <p v-if="contenus && !contenus.length" class="aide">Aucun contenu. Ajoutez le premier texte à faire valider.</p>
      <div class="liste-cartes">
        <article v-for="c in calendrier" :key="c.id" class="carte ligne">
          <header>
            <h3>{{ c.titre }}</h3>
            <span class="pastille" :class="c.approuve ? 'pastille-succes' : 'pastille-attente'">{{ c.approuve ? `Version ${c.version} validée` : `Version ${c.version} à valider` }}</span>
          </header>
          <p class="aide">
            {{ c.libelle_statut }}<template v-if="c.format"> · {{ c.format }}</template><template v-if="c.canal"> · {{ c.canal }}</template>
            <template v-if="c.publie_le"> · diffusé le {{ jourLong(c.publie_le) }}</template>
            <template v-else-if="c.prevu_le"> · prévu le {{ jourLong(c.prevu_le) }}<strong v-if="enRetard(c)" class="retard"> (en retard)</strong></template>
          </p>
          <blockquote v-if="c.texte_publication">{{ c.texte_publication }}<template v-if="c.mots_cles"><br>{{ c.mots_cles }}</template></blockquote>
          <p v-else class="aide">Texte de publication à écrire.</p>
          <p v-if="c.lien"><a :href="c.lien" target="_blank" rel="noopener noreferrer">Voir le support</a></p>
          <p v-if="c.pretest" class="aide">Pré-test : {{ c.pretest }}</p>
          <p v-if="c.approuve" class="aide">
            Validé le {{ c.approuve_le ? formaterDateHeure(c.approuve_le) : '' }} · {{ c.reference }}<template v-if="c.valide_medical"> · relu par {{ c.relecteur }}</template>
          </p>

          <form v-if="valide === c.id" class="validation" @submit.prevent="valider(c)">
            <label class="case">
              <input v-model="accord.valide_direction" type="checkbox" required>
              <span>La direction valide ce texte, tel qu'il est écrit ci-dessus.</span>
            </label>
            <template v-if="campagne?.relecture_clinique_requise">
              <label class="case">
                <input v-model="accord.valide_medical" type="checkbox" required>
                <span>Un professionnel désigné a relu ce texte.</span>
              </label>
              <div class="champ"><label :for="`relecteur-${c.id}`">Nom du relecteur</label><input :id="`relecteur-${c.id}`" v-model="accord.relecteur" required maxlength="120" placeholder="Dr …"></div>
            </template>
            <div class="champ"><label :for="`reference-${c.id}`">Référence de la décision</label><input :id="`reference-${c.id}`" v-model="accord.reference" required maxlength="200" placeholder="Validation du 28 novembre"></div>
            <div class="boutons">
              <button type="submit" class="bouton" :disabled="envoi">Valider la version {{ c.version }}</button>
              <button type="button" class="bouton bouton-discret" @click="valide = null">Fermer</button>
            </div>
          </form>
          <div v-else-if="campagne?.ouverte" class="boutons">
            <button type="button" class="bouton bouton-discret" @click="editer(c)">Modifier</button>
            <button v-if="!c.approuve && c.texte_publication" type="button" class="bouton bouton-secondaire bouton-petit" @click="ouvrirValidation(c)">Valider cette version</button>
            <button v-if="c.approuve" type="button" class="bouton bouton-discret" :disabled="envoi" @click="rouvrir(c)">Retirer la validation</button>
          </div>
        </article>
      </div>
    </AccesRole>
  </section>
</template>

<style scoped>
h2 { margin: 0; }
blockquote { margin: 4px 0; padding: 8px 12px; border-left: 3px solid var(--primaire); background: var(--fond-doux); border-radius: 0 8px 8px 0; }
.validation { border-top: 1px dashed var(--bordure); margin-top: 8px; padding-top: 12px; }
.validation .champ { max-width: 480px; }
.retard { color: var(--danger); }
</style>
