<script setup lang="ts">
import type { ConseilGestion } from '~/types/conseils'

// Conseils écrits par l'équipe : brouillon, puis publication. Texte simple : une ligne vide
// entre deux paragraphes, « ## » pour un intertitre, « - » pour une liste.
useSeoMeta({ title: 'Conseils', robots: 'noindex' })
const { appeler } = useApiBoutique()
const adresse = useAdresseImage()
const { verifie, autorise } = useEquipe()
const conseils = ref<ConseilGestion[]>([])
const choisi = ref<ConseilGestion | null>(null)
const saisie = reactive({ titre: '', resume: '', corps: '', publie: false })
const fichierPhoto = ref<File | null>(null)
const erreur = ref('')
const message = ref('')
const envoi = ref(false)
const apercu = ref(false)

async function charger() {
  if (!autorise.value) return
  try {
    conseils.value = await appeler<ConseilGestion[]>('/api/v1/admin/conseils')
  } catch (e) {
    erreur.value = messageErreur(e)
  }
}

function ouvrir(c: ConseilGestion | null) {
  choisi.value = c
  Object.assign(saisie, c
    ? { titre: c.titre, resume: c.resume, corps: c.corps, publie: !!c.publie_le }
    : { titre: '', resume: '', corps: '', publie: false })
  message.value = ''
  erreur.value = ''
  apercu.value = false
}

async function executer(action: () => Promise<ConseilGestion | void>, succes: string) {
  envoi.value = true
  erreur.value = ''
  message.value = ''
  try {
    const resultat = await action()
    await charger()
    if (resultat) ouvrir(resultat)
    message.value = succes
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    envoi.value = false
  }
}

function enregistrer() {
  const corps = { titre: saisie.titre, resume: saisie.resume, corps: saisie.corps, publie: saisie.publie }
  return executer(
    () => choisi.value
      ? appeler<ConseilGestion>(`/api/v1/admin/conseils/${choisi.value.id}`, { method: 'PATCH', body: corps })
      : appeler<ConseilGestion>('/api/v1/admin/conseils', { method: 'POST', body: corps }),
    saisie.publie ? 'Conseil enregistré et publié.' : 'Brouillon enregistré.',
  )
}

function envoyerPhoto() {
  if (!choisi.value || !fichierPhoto.value) return
  const donnees = new FormData()
  donnees.append('fichier', fichierPhoto.value)
  return executer(() => appeler<ConseilGestion>(`/api/v1/admin/conseils/${choisi.value!.id}/photo`, { method: 'POST', body: donnees }), 'Photo ajoutée.')
}

async function supprimer() {
  if (!choisi.value) return
  const id = choisi.value.id
  await executer(async () => {
    await appeler<void>(`/api/v1/admin/conseils/${id}`, { method: 'DELETE' })
    ouvrir(null)
  }, 'Conseil supprimé.')
}

watch(verifie, charger, { immediate: true })
</script>

<template>
  <section class="conteneur gestion">
    <AccesEquipe>
      <h1>Conseils</h1>
      <p class="aide consigne">
        De courts articles pratiques : entretien des tenues, choix d'une taille, préparation d'un
        logo pour la broderie. Jamais de conseil médical ni d'information sur la santé d'une personne.
      </p>
      <div class="colonnes">
        <nav class="carte liste" aria-label="Conseils écrits">
          <button type="button" class="bouton bouton-secondaire" @click="ouvrir(null)">Écrire un conseil</button>
          <p v-if="!conseils.length" class="aide">Aucun conseil pour le moment.</p>
          <ul>
            <li v-for="c in conseils" :key="c.id">
              <button type="button" class="lien-conseil" :class="{ actif: choisi?.id === c.id }" @click="ouvrir(c)">
                {{ c.titre }}
                <small>{{ c.publie_le ? `Publié le ${formaterDate(c.publie_le)}` : 'Brouillon' }}</small>
              </button>
            </li>
          </ul>
        </nav>

        <form class="carte bloc" @submit.prevent="enregistrer">
          <h2>{{ choisi ? 'Modifier le conseil' : 'Nouveau conseil' }}</h2>
          <div class="champ">
            <label for="conseil-titre">Titre</label>
            <input id="conseil-titre" v-model="saisie.titre" minlength="4" maxlength="120" required>
          </div>
          <div class="champ">
            <label for="conseil-resume">Résumé (une ou deux phrases, montré dans les listes)</label>
            <textarea id="conseil-resume" v-model="saisie.resume" rows="2" minlength="10" maxlength="300" required />
          </div>
          <div class="champ">
            <label for="conseil-corps">Texte</label>
            <textarea id="conseil-corps" v-model="saisie.corps" rows="14" minlength="20" maxlength="20000" required aria-describedby="conseil-format" />
            <span id="conseil-format" class="aide">Une ligne vide entre deux paragraphes. « ## » au début d'une ligne : un intertitre. « - » : un élément de liste.</span>
          </div>
          <label class="case"><input v-model="saisie.publie" type="checkbox"> Publié sur le site</label>
          <p v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</p>
          <p v-if="message" class="alerte alerte-succes" role="status">{{ message }}</p>
          <div class="actions">
            <button type="submit" class="bouton" :disabled="envoi">Enregistrer</button>
            <button type="button" class="bouton bouton-secondaire" @click="apercu = !apercu">{{ apercu ? 'Cacher l\'aperçu' : 'Voir l\'aperçu' }}</button>
            <NuxtLink v-if="choisi?.publie_le" :to="`/conseils/${choisi.slug}`" target="_blank">Voir sur le site</NuxtLink>
            <button v-if="choisi" type="button" class="bouton bouton-discret" :disabled="envoi" @click="supprimer">Supprimer</button>
          </div>
          <div v-if="apercu" class="carte apercu"><TexteConseil :corps="saisie.corps" /></div>

          <fieldset v-if="choisi" class="photo">
            <legend>Photo d'illustration (facultative)</legend>
            <img v-if="choisi.image" :src="adresse(choisi.image)" alt="" width="160" height="90">
            <label for="conseil-photo">Choisir une photo</label>
            <input id="conseil-photo" type="file" accept="image/jpeg,image/png,image/webp" @change="fichierPhoto = ($event.target as HTMLInputElement).files?.[0] ?? null">
            <button type="button" class="bouton bouton-secondaire" :disabled="envoi || !fichierPhoto" @click="envoyerPhoto">Envoyer la photo</button>
          </fieldset>
        </form>
      </div>
    </AccesEquipe>
  </section>
</template>

<style scoped>
.gestion { padding-top: 20px; }
.consigne { max-width: 760px; }
.colonnes { display: grid; gap: 16px; margin-top: 16px; }
@media (min-width: 900px) { .colonnes { grid-template-columns: 280px minmax(0, 1fr); align-items: start; } }
.liste { padding: 14px; display: grid; gap: 10px; }
.liste ul { list-style: none; margin: 0; padding: 0; display: grid; gap: 4px; }
.lien-conseil { width: 100%; display: grid; gap: 2px; text-align: left; padding: 8px 10px; border: 0; border-radius: 8px; background: none; font: inherit; color: var(--texte); cursor: pointer; }
.lien-conseil small { color: var(--texte-doux); }
.lien-conseil.actif, .lien-conseil:hover { background: var(--primaire-clair); }
.bloc { padding: 18px; display: grid; gap: 10px; }
.bloc h2 { margin: 0; font-size: 1.1rem; }
.bloc .champ { margin: 0; }
.bloc textarea { width: 100%; }
.case { display: flex; gap: 8px; align-items: center; }
.actions { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; }
.apercu { padding: 16px; }
.photo { border: 1px solid var(--bordure); border-radius: 10px; padding: 12px; display: grid; gap: 8px; justify-items: start; }
.photo img { border-radius: 6px; object-fit: cover; }
</style>
