<script setup lang="ts">
import type { Bibliotheque, ElementBibliotheque } from '~/types/campagnes'

// La Bibliothèque : les textes publiés et leurs fichiers, rangés par chaîne (YASAL, puis chaque
// partenaire qui publie), comme les vidéos d'une chaîne. On les lit, on copie le texte, on
// télécharge le visuel, sans prendre de mission. Celui qui a déposé un texte peut le retirer,
// le propriétaire aussi. L'API ne remet que ce que chacun a le droit de voir.
const props = defineProps<{ reference?: string; afficherCampagne?: boolean }>()
const { appeler, telecharger } = useApiCampagnes()
const biblio = ref<Bibliotheque | null>(null)
const erreur = ref('')
const message = ref('')
const envoi = ref(false)
const copie = ref<string | null>(null)

async function charger() {
  try {
    biblio.value = await appeler<Bibliotheque>('/api/v1/bibliotheque', { query: props.reference ? { campagne: props.reference } : {} })
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

async function copier(e: ElementBibliotheque) {
  try {
    await navigator.clipboard.writeText([e.texte_publication, e.mots_cles].filter(Boolean).join('\n\n'))
    copie.value = e.id
    setTimeout(() => (copie.value = null), 4000)
  } catch {
    erreur.value = 'La copie automatique est bloquée sur ce téléphone : sélectionnez le texte à la main.'
  }
}

async function obtenir(f: { id: string; nom: string }) {
  erreur.value = ''
  try {
    await telecharger(`/api/v1/fichiers/${f.id}`, f.nom)
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

async function retirer(e: ElementBibliotheque) {
  erreur.value = message.value = ''
  envoi.value = true
  try {
    await appeler(`/api/v1/contenus/${e.id}/retrait`, { method: 'POST' })
    message.value = `« ${e.titre} » est retiré : il n'est plus remis à personne.`
    await charger()
  } catch (x) {
    erreur.value = messageApi(x)
  } finally {
    envoi.value = false
  }
}

const genre = (type: string) => type.startsWith('video/') ? 'la vidéo' : type.startsWith('image/') ? 'le visuel' : type.startsWith('audio/') ? 'le son' : 'le fichier'
const vide = computed(() => !!biblio.value && biblio.value.campagnes.every(c => !c.chaines.length))

onMounted(charger)
</script>

<template>
  <div class="bibliotheque">
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>
    <p v-if="!biblio && !erreur" class="aide" role="status">Chargement…</p>
    <p v-if="vide" class="aide">Rien n'est encore publié dans la Bibliothèque.</p>
    <section v-for="c in biblio?.campagnes ?? []" :key="c.reference">
      <MarqueCampagne v-if="afficherCampagne && c.chaines.length" :reference="c.reference" :nom="c.nom" :identite="c.identite" niveau="h2" :taille="40" />
      <section v-for="ch in c.chaines" :key="ch.id ?? 'yasal'" class="chaine">
        <h3><span class="avatar" aria-hidden="true">{{ ch.nom.slice(0, 1) }}</span> {{ ch.nom }} <span class="aide">· {{ ch.elements.length }} publication{{ ch.elements.length > 1 ? 's' : '' }}</span></h3>
        <div class="grille">
          <article v-for="e in ch.elements" :key="e.id" class="carte element">
            <header>
              <h4>{{ e.titre }}</h4>
              <span v-if="e.en_attente" class="pastille pastille-accent">En attente de validation</span>
            </header>
            <p v-if="e.publie_le" class="aide">Publié le {{ formaterDate(e.publie_le) }}</p>
            <blockquote>{{ e.texte_publication }}<template v-if="e.mots_cles"><br>{{ e.mots_cles }}</template></blockquote>
            <div class="boutons">
              <button type="button" class="bouton bouton-secondaire bouton-petit" @click="copier(e)">{{ copie === e.id ? 'Texte copié' : 'Copier le texte' }}</button>
              <button v-for="f in e.fichiers" :key="f.id" type="button" class="bouton bouton-discret" @click="obtenir(f)">
                Télécharger {{ genre(f.type) }} ({{ poids(f.taille) }})
              </button>
              <a v-if="e.lien" :href="e.lien" target="_blank" rel="noopener noreferrer">Voir en ligne</a>
              <BoutonSupprimer v-if="e.peut_retirer" :envoi="envoi" libelle="Retirer" question="Retirer ce texte de la Bibliothèque ? Il ne sera plus remis à personne." @confirmer="retirer(e)" />
            </div>
          </article>
        </div>
      </section>
    </section>
  </div>
</template>

<style scoped>
.chaine { margin: 14px 0 20px; }
.chaine h3 { display: flex; align-items: center; gap: 8px; margin: 0 0 8px; }
.avatar { display: inline-grid; place-items: center; width: 32px; height: 32px; border-radius: 50%; background: var(--primaire); color: #fff; font-weight: 700; }
.grille { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 280px), 1fr)); gap: 12px; }
.element header { display: flex; flex-wrap: wrap; gap: 6px; align-items: baseline; justify-content: space-between; }
.element h4 { margin: 0; font-size: 1.05rem; }
blockquote { margin: 6px 0; padding: 8px 12px; border-left: 3px solid var(--primaire); background: var(--fond-doux); border-radius: 0 8px 8px 0; white-space: pre-line; }
</style>
