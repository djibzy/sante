<script setup lang="ts">
import type { Contenu, Fichier, ListeFichiers } from '~/types/campagnes'

// Les fichiers de la campagne : supports à diffuser, scripts, quiz, logos, preuves en totaux.
// Le pilotage dépose et décide à qui chaque fichier est remis ; la coordination lit. Un fichier
// joint à un contenu fait partie de sa version : le déposer ou le retirer la remet à valider.
const { reference, campagne, chargerCampagne, erreurCampagne } = useCampagne()
useSeoMeta({ title: 'Fichiers', robots: 'noindex' })
const { appeler, telecharger } = useApiCampagnes()
const { quandPret, pilote } = useMoi()
const liste = ref<ListeFichiers | null>(null)
const contenus = ref<Contenu[]>([])
const erreur = ref('')
const message = ref('')
const envoi = ref(false)
const edite = ref<string | null>(null)
const champFichier = ref<HTMLInputElement | null>(null)
const depot = reactive({
  fichier: null as File | null, categorie: 'support', contenu_id: '', pour_benevoles: false,
  pour_partenaires: false, atteste: false,
})
const reglages = reactive({ nom: '', categorie: 'support', pour_benevoles: false, pour_partenaires: false })
const deposable = computed(() => pilote.value && campagne.value?.cycle !== 'archivee')
const tropLourd = computed(() => !!depot.fichier && !!liste.value && depot.fichier.size > liste.value.taille_max)

async function charger() {
  try {
    liste.value = await appeler<ListeFichiers>(`/api/v1/campagnes/${reference.value}/fichiers`)
    if (pilote.value) contenus.value = await appeler<Contenu[]>(`/api/v1/campagnes/${reference.value}/contenus`)
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

function choisir(evenement: Event) {
  depot.fichier = (evenement.target as HTMLInputElement).files?.[0] ?? null
}

async function deposer() {
  if (!depot.fichier) return
  erreur.value = message.value = ''
  envoi.value = true
  try {
    const corps = new FormData()
    corps.append('fichier', depot.fichier)
    corps.append('categorie', depot.categorie)
    if (depot.contenu_id) corps.append('contenu_id', depot.contenu_id)
    corps.append('pour_benevoles', String(depot.pour_benevoles))
    corps.append('pour_partenaires', String(depot.pour_partenaires))
    corps.append('atteste', String(depot.atteste))
    const depose = await appeler<Fichier>(`/api/v1/campagnes/${reference.value}/fichiers`, { method: 'POST', body: corps })
    message.value = `« ${depose.nom} » déposé.${depose.contenu ? ` Le contenu « ${depose.contenu} » a une nouvelle version, à valider.` : ''}`
    Object.assign(depot, { fichier: null, contenu_id: '', atteste: false })
    if (champFichier.value) champFichier.value.value = ''
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    envoi.value = false
    await charger()
  }
}

async function obtenir(f: Fichier) {
  erreur.value = ''
  try {
    await telecharger(`/api/v1/fichiers/${f.id}`, f.nom)
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

function editer(f: Fichier) {
  erreur.value = message.value = ''
  edite.value = f.id
  Object.assign(reglages, { nom: f.nom, categorie: f.categorie, pour_benevoles: f.pour_benevoles, pour_partenaires: f.pour_partenaires })
}

async function envoyer(action: () => Promise<unknown>, fait: string) {
  erreur.value = message.value = ''
  envoi.value = true
  try {
    await action()
    message.value = fait
    edite.value = null
  } catch (e) {
    erreur.value = messageApi(e)
    if (estConflit(e)) edite.value = null
  } finally {
    envoi.value = false
    await charger()
  }
}

const regler = (f: Fichier) => envoyer(
  () => appeler(`/api/v1/fichiers/${f.id}`, { method: 'PATCH', body: { ...reglages, revision_attendue: f.revision } }),
  `« ${reglages.nom} » : réglages enregistrés.`,
)

const supprimer = (f: Fichier) => envoyer(
  () => appeler(`/api/v1/fichiers/${f.id}`, { method: 'DELETE' }),
  `« ${f.nom} » retiré.${f.contenu ? ` Le contenu « ${f.contenu} » est à valider de nouveau.` : ''}`,
)

quandPret(() => Promise.all([chargerCampagne(), charger()]), COORDINATION)
</script>

<template>
  <section class="conteneur">
    <AccesRole :roles="COORDINATION">
      <EnteteCampagne :campagne="campagne" :reference="reference" :erreur="erreurCampagne" />
      <h2>Fichiers</h2>
      <p class="rappel">
        Supports à diffuser, scripts, quiz, logos, preuves en totaux. Un fichier n'a pas d'adresse publique : il se télécharge ici, selon le rôle.
        <template v-if="liste"> {{ liste.place.fichiers }} fichier{{ liste.place.fichiers > 1 ? 's' : '' }}, {{ poids(liste.place.octets) }} sur {{ poids(liste.place.octets_max) }}.</template>
      </p>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>

      <form v-if="deposable && liste" class="carte fiche" @submit.prevent="deposer">
        <h3>Déposer un fichier</h3>
        <div class="grille-champs">
          <div class="champ large">
            <label for="fichier">Fichier</label>
            <input id="fichier" ref="champFichier" type="file" required accept="image/png,image/jpeg,image/webp,application/pdf,audio/mpeg,audio/mp4,audio/ogg,video/mp4,.m4a,.mp3,.ogg" @change="choisir">
            <span class="aide">{{ liste.types_admis }}, {{ poids(liste.taille_max) }} au plus. Une image est réenregistrée sans ses métadonnées (position, appareil).</span>
            <span v-if="tropLourd" class="alerte alerte-erreur" role="alert">Ce fichier pèse {{ poids(depot.fichier!.size) }} : partagez-le plutôt par un lien.</span>
          </div>
          <div class="champ">
            <label for="categorie">Rangement</label>
            <select id="categorie" v-model="depot.categorie"><option v-for="c in liste.categories" :key="c.cle" :value="c.cle">{{ c.libelle }}</option></select>
          </div>
          <div v-if="campagne?.ouverte" class="champ">
            <label for="contenu">Joindre à un contenu</label>
            <select id="contenu" v-model="depot.contenu_id">
              <option value="">Aucun : fichier de la campagne</option>
              <option v-for="c in contenus" :key="c.id" :value="c.id">{{ c.titre }}</option>
            </select>
            <span class="aide">Joint à un contenu, le fichier fait partie de sa version : elle sera à valider de nouveau.</span>
          </div>
        </div>
        <label class="case"><input v-model="depot.pour_benevoles" type="checkbox"><span>Le remettre aux bénévoles de la campagne.</span></label>
        <label class="case"><input v-model="depot.pour_partenaires" type="checkbox"><span>Le remettre aux partenaires, dans leur espace.</span></label>
        <label class="case attestation"><input v-model="depot.atteste" type="checkbox" required><span>{{ liste.attestation }}</span></label>
        <div class="boutons"><button type="submit" class="bouton" :disabled="envoi || !depot.fichier || !depot.atteste || tropLourd">Déposer</button></div>
      </form>

      <p v-if="liste && !liste.fichiers.length" class="aide">Aucun fichier dans cette campagne.</p>
      <div class="liste-cartes">
        <article v-for="f in liste?.fichiers ?? []" :key="f.id" class="carte ligne">
          <header>
            <h3>{{ f.nom }}</h3>
            <span class="pastille">{{ poids(f.taille) }}</span>
          </header>
          <p class="aide">
            {{ f.libelle_categorie }} · déposé le {{ formaterDate(f.depose_le) }}<template v-if="f.contenu"> · joint à « {{ f.contenu }} »</template>
          </p>
          <p class="aide">
            Remis : {{ [f.pour_benevoles ? 'aux bénévoles' : '', f.pour_partenaires ? 'aux partenaires' : ''].filter(Boolean).join(' et ') || 'à la coordination seulement' }}
            · empreinte <code>{{ f.empreinte }}</code>
          </p>
          <form v-if="edite === f.id && liste" class="reglages" @submit.prevent="regler(f)">
            <div class="grille-champs">
              <div class="champ"><label :for="`nom-${f.id}`">Nom</label><input :id="`nom-${f.id}`" v-model="reglages.nom" required maxlength="150"></div>
              <div class="champ">
                <label :for="`categorie-${f.id}`">Rangement</label>
                <select :id="`categorie-${f.id}`" v-model="reglages.categorie"><option v-for="c in liste.categories" :key="c.cle" :value="c.cle">{{ c.libelle }}</option></select>
              </div>
            </div>
            <label class="case"><input v-model="reglages.pour_benevoles" type="checkbox"><span>Remis aux bénévoles.</span></label>
            <label class="case"><input v-model="reglages.pour_partenaires" type="checkbox"><span>Remis aux partenaires.</span></label>
            <div class="boutons">
              <button type="submit" class="bouton" :disabled="envoi">Enregistrer</button>
              <button type="button" class="bouton bouton-discret" @click="edite = null">Fermer</button>
              <BoutonSupprimer :envoi="envoi" :question="`Retirer « ${f.nom} » ?`" @confirmer="supprimer(f)" />
            </div>
          </form>
          <div v-else class="boutons">
            <button type="button" class="bouton bouton-secondaire bouton-petit" @click="obtenir(f)">Télécharger</button>
            <button v-if="deposable" type="button" class="bouton bouton-discret" @click="editer(f)">Régler</button>
          </div>
        </article>
      </div>
    </AccesRole>
  </section>
</template>

<style scoped>
h2 { margin: 0 0 4px; }
.ligne h3 { overflow-wrap: anywhere; }
.attestation { margin-top: 6px; padding-top: 10px; border-top: 1px dashed var(--bordure); }
.reglages { border-top: 1px dashed var(--bordure); margin-top: 8px; padding-top: 12px; }
code { font-size: 0.85em; }
</style>
