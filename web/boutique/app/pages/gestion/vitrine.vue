<script setup lang="ts">
// Vitrine : les bannières de nos propres offres (campagnes, formations, matériel), les photos
// « avant / après la broderie » et, pour le propriétaire, « Ils nous font confiance ».
useSeoMeta({ title: 'Vitrine', robots: 'noindex' })
interface BanniereGestion {
  id: string
  titre: string
  lien: string
  emplacement: 'haut' | 'cote'
  image: string | null
  debut: string | null
  fin: string | null
  position: number
  est_active: boolean
  visible: boolean
}
const { appeler } = useApiBoutique()
const adresse = useAdresseImage()
const { verifie, autorise } = useEquipe()
const { estProprietaire } = useDroits()
const { structures, avantApres } = await useVitrine()

const bannieres = ref<BanniereGestion[]>([])
const nouvelle = reactive({ titre: '', lien: '', emplacement: 'haut' as 'haut' | 'cote', debut: '', fin: '' })
const images = reactive<Record<string, File | null>>({})
const photosBroderie = reactive<{ avant: File | null, apres: File | null }>({ avant: null, apres: null })
const structure = reactive({ nom: '', ville: '', accord: false })
const logos = reactive<Record<string, File | null>>({})
const erreur = ref('')
const message = ref('')
const envoi = ref(false)

async function charger() {
  if (!autorise.value) return
  try {
    bannieres.value = await appeler<BanniereGestion[]>('/api/v1/admin/bannieres')
  } catch (e) {
    erreur.value = messageErreur(e)
  }
}

async function executer(action: () => Promise<unknown>, succes: string) {
  envoi.value = true
  erreur.value = ''
  message.value = ''
  try {
    await action()
    await Promise.all([charger(), refreshNuxtData(CLE_VITRINE)])
    message.value = succes
    return true
  } catch (e) {
    erreur.value = messageErreur(e)
    return false
  } finally {
    envoi.value = false
  }
}

const fichier = (f: File) => {
  const donnees = new FormData()
  donnees.append('fichier', f)
  return donnees
}
const choisir = (e: Event) => (e.target as HTMLInputElement).files?.[0] ?? null

async function creerBanniere() {
  const ok = await executer(() => appeler('/api/v1/admin/bannieres', {
    method: 'POST',
    body: { titre: nouvelle.titre, lien: nouvelle.lien, emplacement: nouvelle.emplacement, debut: nouvelle.debut || null, fin: nouvelle.fin || null },
  }), 'Bannière créée : ajoutez son image pour qu\'elle paraisse.')
  if (ok) Object.assign(nouvelle, { titre: '', lien: '', debut: '', fin: '' })
}
const envoyerImage = (b: BanniereGestion) => images[b.id] && executer(
  () => appeler(`/api/v1/admin/bannieres/${b.id}/image`, { method: 'POST', body: fichier(images[b.id]!) }), 'Image enregistrée.')
const basculer = (b: BanniereGestion) => executer(
  () => appeler(`/api/v1/admin/bannieres/${b.id}`, { method: 'PATCH', body: { est_active: !b.est_active } }),
  b.est_active ? 'Bannière suspendue.' : 'Bannière reprise.')
const supprimerBanniere = (b: BanniereGestion) => executer(
  () => appeler(`/api/v1/admin/bannieres/${b.id}`, { method: 'DELETE' }), 'Bannière supprimée.')

const envoyerBroderie = (cote: 'avant' | 'apres') => photosBroderie[cote] && executer(
  () => appeler(`/api/v1/admin/broderie/${cote}`, { method: 'POST', body: fichier(photosBroderie[cote]!) }), 'Photo enregistrée.')
const retirerBroderie = () => executer(() => appeler('/api/v1/admin/broderie', { method: 'DELETE' }), 'Photos retirées.')

async function ajouterStructure() {
  const ok = await executer(() => appeler('/api/v1/admin/structures-clientes', {
    method: 'POST', body: { nom: structure.nom, ville: structure.ville.trim() || null, accord: structure.accord },
  }), 'Structure ajoutée.')
  if (ok) Object.assign(structure, { nom: '', ville: '', accord: false })
}
const envoyerLogo = (id: string) => logos[id] && executer(
  () => appeler(`/api/v1/admin/structures-clientes/${id}/logo`, { method: 'POST', body: fichier(logos[id]!) }), 'Logo enregistré.')
const retirerStructure = (id: string) => executer(
  () => appeler(`/api/v1/admin/structures-clientes/${id}`, { method: 'DELETE' }), 'Structure retirée.')

const periode = (b: BanniereGestion) => [b.debut && `du ${formaterDate(b.debut)}`, b.fin && `au ${formaterDate(b.fin)}`].filter(Boolean).join(' ') || 'sans date de fin'

watch(verifie, charger, { immediate: true })
</script>

<template>
  <section class="conteneur gestion">
    <AccesEquipe>
      <h1>Vitrine</h1>
      <p v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</p>
      <p v-if="message" class="alerte alerte-succes" role="status">{{ message }}</p>

      <section class="carte bloc" aria-labelledby="titre-bannieres">
        <h2 id="titre-bannieres">Bannières</h2>
        <p class="aide">
          Pour nos campagnes, formations et matériels. « En haut » : une image large de
          1600 × 320 pixels, sous l'en-tête. « Sur le côté » : une image verticale de
          320 × 1200, dans les marges d'un grand écran et avant le pied de page ailleurs. Deux
          bannières au plus par emplacement sont montrées, dans l'ordre de la liste. Une
          bannière peut être animée (GIF ou WebP animé, 1,5 Mo au plus une fois convertie) ;
          qui a demandé moins d'animations sur son téléphone voit seulement la première image.
        </p>
        <ul class="liste-bannieres">
          <li v-for="b in bannieres" :key="b.id" class="une-banniere">
            <img v-if="b.image" :src="adresse(b.image)" alt="" :class="b.emplacement" width="240" height="60">
            <div class="infos">
              <strong>{{ b.titre }}</strong>
              <span class="aide">{{ b.emplacement === 'haut' ? 'En haut' : 'Sur le côté' }} · {{ periode(b) }} · vers {{ b.lien }}</span>
              <span class="etat" :class="{ visible: b.visible }">{{ b.visible ? 'Sur le site aujourd\'hui' : !b.image ? 'Image à ajouter' : !b.est_active ? 'Suspendue' : 'Hors de ses dates' }}</span>
            </div>
            <div class="actions">
              <label :for="`image-${b.id}`" class="visuellement-cache">Image de « {{ b.titre }} »</label>
              <input :id="`image-${b.id}`" type="file" accept="image/jpeg,image/png,image/webp,image/gif" @change="images[b.id] = choisir($event)">
              <button type="button" class="bouton bouton-secondaire" :disabled="envoi || !images[b.id]" @click="envoyerImage(b)">Envoyer l'image</button>
              <button type="button" class="bouton bouton-discret" :disabled="envoi" @click="basculer(b)">{{ b.est_active ? 'Suspendre' : 'Reprendre' }}</button>
              <button type="button" class="bouton bouton-discret" :disabled="envoi" @click="supprimerBanniere(b)">Supprimer</button>
            </div>
          </li>
        </ul>
        <form class="nouvelle" @submit.prevent="creerBanniere">
          <h3>Nouvelle bannière</h3>
          <div class="champ"><label for="banniere-titre">Ce que dit la bannière (lu par les lecteurs d'écran)</label><input id="banniere-titre" v-model="nouvelle.titre" minlength="3" maxlength="120" required></div>
          <div class="champ"><label for="banniere-lien">Lien : une page de la boutique (/rayons/kits) ou https://…</label><input id="banniere-lien" v-model="nouvelle.lien" maxlength="300" required placeholder="/rayons/campagnes"></div>
          <div class="champ">
            <label for="banniere-emplacement">Emplacement</label>
            <select id="banniere-emplacement" v-model="nouvelle.emplacement"><option value="haut">En haut</option><option value="cote">Sur le côté</option></select>
          </div>
          <div class="champ"><label for="banniere-debut">À partir du (facultatif)</label><input id="banniere-debut" v-model="nouvelle.debut" type="date"></div>
          <div class="champ"><label for="banniere-fin">Jusqu'au (facultatif)</label><input id="banniere-fin" v-model="nouvelle.fin" type="date"></div>
          <button type="submit" class="bouton" :disabled="envoi">Créer la bannière</button>
        </form>
      </section>

      <section class="carte bloc" aria-labelledby="titre-avant-apres">
        <h2 id="titre-avant-apres">Avant / après la broderie</h2>
        <p class="aide">Deux photos de la même blouse, prises au même endroit et sous le même angle : sans broderie, puis brodée. Elles paraissent sur la page Broderie quand les deux sont envoyées.</p>
        <div class="deux">
          <div v-for="cote in (['avant', 'apres'] as const)" :key="cote" class="champ">
            <img v-if="avantApres[cote]" :src="adresse(avantApres[cote]!)" alt="" width="120" height="150" class="vignette">
            <label :for="`broderie-${cote}`">{{ cote === 'avant' ? 'Avant (sans broderie)' : 'Après (brodée)' }}</label>
            <input :id="`broderie-${cote}`" type="file" accept="image/jpeg,image/png,image/webp" @change="photosBroderie[cote] = choisir($event)">
            <button type="button" class="bouton bouton-secondaire" :disabled="envoi || !photosBroderie[cote]" @click="envoyerBroderie(cote)">Envoyer</button>
          </div>
        </div>
        <button v-if="avantApres.avant || avantApres.apres" type="button" class="bouton bouton-discret" :disabled="envoi" @click="retirerBroderie">Retirer les deux photos</button>
      </section>

      <section v-if="estProprietaire" class="carte bloc" aria-labelledby="titre-confiance-gestion">
        <h2 id="titre-confiance-gestion">Ils nous font confiance</h2>
        <p class="aide">Seulement les structures qui ont accepté d'être citées. Montrées sur l'accueil et la page des services.</p>
        <ul class="liste-structures">
          <li v-for="s in structures" :key="s.id">
            <img v-if="s.logo" :src="adresse(s.logo)" alt="" width="80" height="40">
            <strong>{{ s.nom }}</strong><span v-if="s.ville" class="aide">{{ s.ville }}</span>
            <label :for="`logo-${s.id}`" class="visuellement-cache">Logo de {{ s.nom }}</label>
            <input :id="`logo-${s.id}`" type="file" accept="image/jpeg,image/png,image/webp" @change="logos[s.id] = choisir($event)">
            <button type="button" class="bouton bouton-secondaire" :disabled="envoi || !logos[s.id]" @click="envoyerLogo(s.id)">Envoyer le logo</button>
            <button type="button" class="bouton bouton-discret" :disabled="envoi" @click="retirerStructure(s.id)">Retirer</button>
          </li>
        </ul>
        <form class="nouvelle" @submit.prevent="ajouterStructure">
          <div class="champ"><label for="structure-nom">Nom de la structure</label><input id="structure-nom" v-model="structure.nom" minlength="2" maxlength="120" required></div>
          <div class="champ"><label for="structure-ville">Ville (facultatif)</label><input id="structure-ville" v-model="structure.ville" maxlength="60"></div>
          <label class="case"><input v-model="structure.accord" type="checkbox" required> Cette structure a accepté d'être citée sur le site</label>
          <button type="submit" class="bouton" :disabled="envoi">Ajouter</button>
        </form>
      </section>
    </AccesEquipe>
  </section>
</template>

<style scoped>
.gestion { padding-top: 20px; display: grid; gap: 16px; }
.gestion h1 { margin: 0; }
.bloc { padding: 18px; display: grid; gap: 12px; margin-top: 16px; }
.bloc h2 { margin: 0; font-size: 1.15rem; }
.bloc h3 { margin: 0; font-size: 1rem; }
.bloc .aide { margin: 0; max-width: 80ch; }
.liste-bannieres, .liste-structures { list-style: none; margin: 0; padding: 0; display: grid; gap: 10px; }
.une-banniere { display: grid; gap: 10px; padding: 10px; border: 1px solid var(--bordure); border-radius: 10px; }
@media (min-width: 900px) { .une-banniere { grid-template-columns: 240px minmax(0, 1fr); } .une-banniere .actions { grid-column: 1 / -1; } }
.une-banniere img { width: 240px; height: 60px; object-fit: cover; border-radius: 6px; background: var(--fond-doux); }
.une-banniere img.cote { width: 60px; height: 160px; }
.infos { display: grid; gap: 4px; min-width: 0; overflow-wrap: anywhere; }
.etat { font-weight: 700; color: var(--texte-doux); }
.etat.visible { color: #0b7a3e; }
.actions { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
.actions input[type=file], .liste-structures input[type=file] { max-width: 100%; }
.nouvelle { display: grid; gap: 8px; padding-top: 8px; border-top: 1px solid var(--bordure); }
.nouvelle .champ { margin: 0; }
.nouvelle .bouton { justify-self: start; }
.deux { display: grid; gap: 16px; grid-template-columns: repeat(auto-fit, minmax(min(100%, 240px), 1fr)); }
.deux .champ { display: grid; gap: 6px; justify-items: start; margin: 0; }
.vignette { object-fit: cover; border-radius: 6px; }
.liste-structures li { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; padding: 8px 0; border-bottom: 1px solid var(--bordure); }
.liste-structures img { object-fit: contain; }
.case { display: flex; gap: 8px; align-items: center; }
</style>
