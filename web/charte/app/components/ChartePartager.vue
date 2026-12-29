<script setup lang="ts">
// Partager une page publique : WhatsApp d'abord, un statut, puis les autres réseaux et le lien.
// À ne poser que sur une page que tout le monde peut ouvrir (essais/partage.py en tient la liste) :
// jamais sur un compte, une commande, un résultat ou le guide des symptômes.
defineOptions({ inheritAttrs: false })
const props = withDefaults(defineProps<{
  titre: string
  detail?: string
  /** Une photo publique de la page, pour l'image du statut. */
  photo?: string | null
  libelle?: string
}>(), { detail: '', photo: null, libelle: 'Partager' })

const chemin = useRoute().path
const id = useId()
const ouvert = ref(false)
const fenetre = useTemplateRef<HTMLDialogElement>('fenetre')
const partage = ref<Partage>({ titre: '', lien: '' })
const image = shallowRef<File | null>(null)
const apercu = ref('')
const annonce = ref('')
const autres = ref(false)
const manuel = ref(false)
const whatsapp = computed(() => lienWhatsAppDePartage(partage.value))
const reseaux = computed(() => reseauxDePartage(partage.value))

async function ouvrir() {
  partage.value = { titre: props.titre, detail: props.detail, lien: lienPublic(location.origin, chemin) }
  autres.value = 'share' in navigator
  annonce.value = ''
  manuel.value = false
  ouvert.value = true
  await nextTick()
  fenetre.value?.showModal()
  // Prête avant le geste : un navigateur n'ouvre le partage que juste après un toucher.
  try {
    const faite = await imageDeStatut(partage.value, props.photo)
    if (!ouvert.value) return
    image.value = faite
    apercu.value = URL.createObjectURL(faite)
  } catch {
    image.value = null
  }
}
function oublier() {
  ouvert.value = false
  if (apercu.value) URL.revokeObjectURL(apercu.value)
  apercu.value = ''
  image.value = null
}
onBeforeUnmount(oublier)
const fermer = () => fenetre.value?.close()

async function copier(texte: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(texte)
    return true
  } catch {
    return false
  }
}
async function copierLeLien() {
  if (await copier(partage.value.lien)) annonce.value = 'Lien copié.'
  else {
    manuel.value = true
    annonce.value = 'La copie est bloquée : gardez le doigt sur le lien pour le copier.'
  }
}
/** L'image et le lien vers WhatsApp, où la personne choisit « Mon statut ». */
async function statut() {
  if (!image.value) return
  const files = [image.value]
  // Certains téléphones ne gardent que l'image : le texte est aussi copié, prêt à coller en légende.
  const copie = copier(messageDePartage(partage.value))
  if (navigator.canShare?.({ files })) {
    try {
      await navigator.share({ files, text: messageDePartage(partage.value) })
      return
    } catch (e) {
      if ((e as Error).name === 'AbortError') return // partage refermé : rien à dire
    }
  }
  const lien = document.createElement('a')
  lien.href = apercu.value
  lien.download = image.value.name
  lien.click()
  annonce.value = await copie
    ? 'Image téléchargée et lien copié. Dans WhatsApp, ouvrez Statut, choisissez l\'image et collez le lien.'
    : 'Image téléchargée. Dans WhatsApp, ouvrez Statut et choisissez-la.'
}
async function ailleurs() {
  const { titre, detail, lien } = partage.value
  try {
    await navigator.share({ title: titre, text: [titre, detail].filter(Boolean).join('\n'), url: lien })
  } catch { /* partage refermé : rien à dire */ }
}
</script>

<template>
  <button type="button" class="bouton bouton-secondaire" aria-haspopup="dialog" v-bind="$attrs" @click="ouvrir">
    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 15V4M8 8l4-4 4 4M5 12v8h14v-8" /></svg>
    {{ libelle }}
  </button>
  <Teleport v-if="ouvert" to="body">
    <dialog ref="fenetre" class="partage-yasal" :aria-labelledby="id" @close="oublier" @click.self="fermer">
      <div class="dedans">
        <div class="tete">
          <h2 :id="id">Partager</h2>
          <button type="button" class="fermer" aria-label="Fermer" @click="fermer">
            <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18" /></svg>
          </button>
        </div>
        <p class="objet"><strong>{{ partage.titre }}</strong><span v-if="partage.detail">{{ partage.detail }}</span></p>
        <a :href="whatsapp" target="_blank" rel="noopener" class="bouton whatsapp">Envoyer sur WhatsApp</a>
        <div class="statut">
          <span class="vignette"><img v-if="apercu" :src="apercu" alt="Image du statut" width="72" height="128"></span>
          <div>
            <button type="button" class="bouton bouton-secondaire" :disabled="!image" @click="statut">Mettre en statut</button>
            <p>Choisissez WhatsApp, puis « Mon statut ». L'image va aussi dans une story.</p>
          </div>
        </div>
        <ul>
          <li v-for="r in reseaux" :key="r.cle"><a :href="r.adresse" target="_blank" rel="noopener">{{ r.nom }}</a></li>
          <li><button type="button" @click="copierLeLien">Copier le lien</button></li>
          <li v-if="autres"><button type="button" @click="ailleurs">Autre application</button></li>
        </ul>
        <p v-if="manuel" class="lien">{{ partage.lien }}</p>
        <p class="annonce" role="status">{{ annonce }}</p>
      </div>
    </dialog>
  </Teleport>
</template>

<style scoped>
.partage-yasal {
  width: min(100%, 440px); max-width: 100%; max-height: 92dvh; padding: 0; border: 0; border-radius: 20px;
  background: var(--surface); color: var(--texte); font-size: 1rem; text-align: left;
}
.partage-yasal::backdrop { background: rgb(15 20 18 / 0.55); }
@media (max-width: 560px) { .partage-yasal { width: 100%; margin: auto 0 0; border-radius: 20px 20px 0 0; } }
.dedans { padding: 18px 20px calc(18px + env(safe-area-inset-bottom)); }
.tete { display: flex; align-items: center; justify-content: space-between; }
.tete h2 { margin: 0; font-size: 1.4rem; }
.fermer { display: grid; place-items: center; width: 44px; height: 44px; margin-right: -10px; border: 0; border-radius: 50%; background: none; color: inherit; cursor: pointer; }
.objet { display: grid; margin: 6px 0 16px; overflow-wrap: anywhere; }
.objet span { color: var(--texte-doux); }
.partage-yasal .whatsapp { width: 100%; background: #0b7a4b; color: #fff; }
.partage-yasal .whatsapp:hover { background: #075e39; }
.statut { display: flex; align-items: center; gap: 16px; margin: 16px 0; }
.vignette { flex: none; width: 72px; height: 128px; overflow: hidden; border-radius: 8px; background: var(--fond-doux); }
.statut p { margin: 8px 0 0; color: var(--texte-doux); font-size: 0.92rem; }
ul { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 0 20px; margin: 0; padding: 0; list-style: none; }
li a, li button {
  display: flex; align-items: center; width: 100%; min-height: 48px; padding: 0; border: 0; border-top: 1px solid var(--bordure);
  background: none; color: inherit; font: inherit; font-weight: 650; text-align: left; text-decoration: none; cursor: pointer;
}
li a:hover, li button:hover { text-decoration: underline; }
.lien { margin: 12px 0 0; overflow-wrap: anywhere; user-select: all; }
.annonce { margin: 10px 0 0; color: var(--succes); font-weight: 600; }
.annonce:empty { display: none; }
</style>
