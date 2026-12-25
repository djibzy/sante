<script setup lang="ts">
import type { Affiche } from '~/types/campagnes'

// Composer la page d'accueil : la grande image du haut, les publications, les publicités. Tout ce
// qui est ici se lit sans compte ; les images y sont publiques.
useSeoMeta({ title: 'Page d\'accueil', robots: 'noindex' })
const { appeler } = useApiCampagnes()
const { moi, quandPret } = useMoi()
const affiches = ref<Affiche[] | null>(null)
const erreur = ref('')
const message = ref('')
const envoi = ref(false)
const editee = ref<string | null>(null) // un identifiant, « nouvelle », ou rien
const image = ref<File | null>(null)
const apercu = ref('')
const GENRES = [
  { cle: 'publication', nom: 'Publication', aide: 'Une nouvelle, un événement.' },
  { cle: 'publicite', nom: 'Publicité', aide: 'Affichée avec la mention « Publicité ».' },
  { cle: 'banniere', nom: 'Grande image', aide: 'Le haut de la page. La plus récente s\'affiche.' },
] as const
const VIDE = { genre: 'publication' as Affiche['genre'], titre: '', texte: '', lien: '', libelle_lien: '', visible: true, debut_le: '', jusqu_au: '' }
const fiche = reactive({ ...VIDE })

async function charger() {
  try {
    affiches.value = await appeler<Affiche[]>('/api/v1/admin/affiches')
  } catch (e) {
    erreur.value = messageApi(e)
  }
}
quandPret(async () => { if (moi.value?.gere_les_acces) await charger() }, PILOTAGE)

function oublierImage() {
  if (apercu.value) URL.revokeObjectURL(apercu.value)
  apercu.value = ''
  image.value = null
}
onBeforeUnmount(oublierImage)
function editer(a: Affiche | null) {
  erreur.value = message.value = ''
  oublierImage()
  editee.value = a?.id ?? 'nouvelle'
  Object.assign(fiche, a
    ? { genre: a.genre, titre: a.titre, texte: a.texte, lien: a.lien, libelle_lien: a.libelle_lien, visible: a.visible, debut_le: a.debut_le, jusqu_au: a.jusqu_au ?? '' }
    : { ...VIDE, debut_le: aujourdHui() })
}
function choisir(e: Event) {
  const f = (e.target as HTMLInputElement).files?.[0]
  if (!f) return
  oublierImage()
  image.value = f
  apercu.value = URL.createObjectURL(f)
}
const courante = computed(() => affiches.value?.find(a => a.id === editee.value) ?? null)

async function enregistrer() {
  erreur.value = message.value = ''
  envoi.value = true
  try {
    const corps = { ...fiche, debut_le: fiche.debut_le || null, jusqu_au: fiche.jusqu_au || null }
    // La nouvelle publication reste cachée jusqu'à ce que son image soit arrivée.
    const avecImage = !courante.value && !!image.value
    let a = courante.value
      ? await appeler<Affiche>(`/api/v1/admin/affiches/${courante.value.id}`, { method: 'PATCH', body: { ...corps, revision_attendue: courante.value.revision } })
      : await appeler<Affiche>('/api/v1/admin/affiches', { method: 'POST', body: avecImage ? { ...corps, visible: false } : corps })
    if (image.value) {
      const formulaire = new FormData()
      formulaire.append('fichier', image.value)
      try {
        a = await appeler<Affiche>(`/api/v1/admin/affiches/${a.id}/image`, { method: 'PUT', body: formulaire })
      } catch (e) {
        // Le texte est gardé : on reste sur cette publication pour choisir une autre image.
        await charger()
        editee.value = a.id
        throw e
      }
      if (avecImage && fiche.visible) a = await appeler<Affiche>(`/api/v1/admin/affiches/${a.id}`, { method: 'PATCH', body: { ...corps, revision_attendue: a.revision } })
    }
    message.value = a.visible ? `« ${a.titre} » est sur la page d'accueil.` : `« ${a.titre} » est gardée, cachée.`
    editee.value = null
    oublierImage()
    await charger()
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    envoi.value = false
  }
}

async function supprimer() {
  if (!courante.value) return
  envoi.value = true
  try {
    await appeler(`/api/v1/admin/affiches/${courante.value.id}`, { method: 'DELETE' })
    message.value = 'Supprimée.'
    editee.value = null
    await charger()
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    envoi.value = false
  }
}
</script>

<template>
  <section class="conteneur">
    <AccesRole :roles="PILOTAGE">
      <div class="entete-page">
        <h1>Page d'accueil</h1>
        <div class="boutons">
          <button v-if="!editee && moi?.gere_les_acces" type="button" class="bouton bouton-petit" @click="editer(null)">Ajouter</button>
          <NuxtLink to="/bienvenue" class="bouton bouton-secondaire bouton-petit">Voir la page</NuxtLink>
        </div>
      </div>
      <p v-if="!moi?.gere_les_acces" class="aide">Le propriétaire compose cette page.</p>
      <template v-else>
        <p class="rappel">Tout le monde voit ces textes et ces images, sans compte.</p>
        <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
        <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>

        <form v-if="editee" class="carte fiche" @submit.prevent="enregistrer">
          <fieldset>
            <legend>C'est…</legend>
            <div class="choix">
              <label v-for="g in GENRES" :key="g.cle"><input v-model="fiche.genre" type="radio" name="genre" :value="g.cle"> {{ g.nom }}</label>
            </div>
            <p class="aide">{{ GENRES.find(g => g.cle === fiche.genre)?.aide }}</p>
          </fieldset>
          <div class="champ">
            <label for="image">Image</label>
            <img v-if="apercu" :src="apercu" alt="Aperçu de l'image choisie" class="apercu">
            <ImageAffiche v-else-if="courante?.image" :affiche="courante" class="apercu" />
            <input id="image" type="file" accept="image/jpeg,image/png,image/webp" @change="choisir">
            <span class="aide">JPEG, PNG ou WebP. Une personne reconnaissable doit avoir donné son accord.</span>
          </div>
          <div class="champ"><label for="titre">Titre</label><input id="titre" v-model="fiche.titre" required minlength="2" maxlength="200" placeholder="Journée de dépistage gratuit"></div>
          <div class="champ"><label for="texte">Texte (facultatif)</label><textarea id="texte" v-model="fiche.texte" maxlength="600" rows="3" /></div>
          <div class="grille-champs">
            <div class="champ"><label for="lien">Lien (facultatif)</label><input id="lien" v-model="fiche.lien" maxlength="1500" placeholder="/missions ou https://…"></div>
            <div class="champ"><label for="libelle-lien">Texte du bouton</label><input id="libelle-lien" v-model="fiche.libelle_lien" maxlength="40" placeholder="En savoir plus"></div>
            <div class="champ"><label for="debut">Du</label><ChampDate id="debut" v-model="fiche.debut_le" /></div>
            <div class="champ"><label for="fin">Au (facultatif)</label><ChampDate id="fin" v-model="fiche.jusqu_au" /></div>
          </div>
          <label class="case"><input v-model="fiche.visible" type="checkbox"><span>Visible sur la page d'accueil</span></label>
          <div class="boutons">
            <button type="submit" class="bouton" :disabled="envoi">{{ fiche.visible ? 'Publier' : 'Enregistrer' }}</button>
            <button type="button" class="bouton bouton-discret" @click="editee = null">Fermer</button>
            <BoutonSupprimer v-if="courante" :envoi="envoi" question="Supprimer cette publication ?" @confirmer="supprimer" />
          </div>
        </form>

        <p v-if="affiches && !affiches.length && !editee" class="aide">Rien pour le moment : la page montre son image d'origine, les campagnes et les missions.</p>
        <div class="liste-cartes">
          <article v-for="a in affiches ?? []" :key="a.id" class="carte ligne-affiche">
            <ImageAffiche :affiche="a" />
            <div>
              <h2>{{ a.titre }}</h2>
              <p class="aide">{{ a.libelle_genre }} · {{ a.visible ? `depuis le ${jourLong(a.debut_le)}` : 'cachée' }}<template v-if="a.jusqu_au">, jusqu'au {{ jourLong(a.jusqu_au) }}</template></p>
              <button type="button" class="bouton bouton-discret" :aria-label="`Modifier « ${a.titre} »`" @click="editer(a)">Modifier</button>
            </div>
          </article>
        </div>
      </template>
    </AccesRole>
  </section>
</template>

<style scoped>
.apercu { width: 100%; max-width: 420px; aspect-ratio: 16 / 9; object-fit: cover; border-radius: 12px; }
.champ input[type=file] { padding: 10px; }
.ligne-affiche { display: flex; gap: 14px; align-items: flex-start; }
.ligne-affiche .image-affiche { flex: none; width: 118px; aspect-ratio: 4 / 3; object-fit: cover; border-radius: 10px; }
.ligne-affiche h2 { margin: 0; font-size: 1.05rem; overflow-wrap: anywhere; }
.ligne-affiche p { margin: 0; }
.ligne-affiche .bouton { padding-inline: 0; }
</style>
