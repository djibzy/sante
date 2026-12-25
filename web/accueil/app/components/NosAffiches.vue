<script setup lang="ts">
// En attendant le magazine : les affiches de la première campagne, en éventail puis lisibles une à une.
const { campagnes } = useEspaces()
const AFFICHES = [
  { image: 'quiz', texte: 'VIH et sida : est-ce la même chose ?' },
  { image: 'reponse', texte: 'La réponse : non. Ce n\'est pas la même chose.' },
  { image: 'virus', texte: 'Le VIH, c\'est le virus.' },
  { image: 'a-retenir', texte: 'À retenir : le VIH est le virus, le sida est le stade avancé. Pour savoir si l\'on vit avec le VIH, il n\'y a qu\'un moyen : le test.' },
]
const EVENTAIL = ['reponse', 'a-retenir', 'quiz']
const ouvertes = ref(false)

// Partager une affiche : l'image elle-même quand le téléphone le permet, sinon son texte et l'adresse
// de la page dans WhatsApp. En JPEG : WhatsApp prend une image WebP pour un autocollant.
const { compterPassage } = usePassages()
const partage = ref('')
async function enJpeg(image: string): Promise<File> {
  const dessin = new Image()
  dessin.src = `/campagnes/${image}.webp`
  await dessin.decode()
  const toile = document.createElement('canvas')
  toile.width = dessin.naturalWidth
  toile.height = dessin.naturalHeight
  toile.getContext('2d')!.drawImage(dessin, 0, 0)
  const contenu = await new Promise<Blob | null>(fini => toile.toBlob(fini, 'image/jpeg', 0.9))
  if (!contenu) throw new Error('image illisible')
  return new File([contenu], `yasal-sante-${image}.jpg`, { type: 'image/jpeg' })
}
async function partager(affiche: { image: string, texte: string }) {
  compterPassage('porte', 'partager')
  partage.value = affiche.image
  const texte = `${affiche.texte} ${location.origin}/#informer`
  try {
    const files = [await enJpeg(affiche.image)]
    if (navigator.canShare?.({ files })) await navigator.share({ files, text: texte })
    else location.href = `https://wa.me/?text=${encodeURIComponent(texte)}`
  } catch (e) {
    // La personne a refermé la fenêtre de partage : ce n'est pas une panne.
    if ((e as Error).name !== 'AbortError') location.href = `https://wa.me/?text=${encodeURIComponent(texte)}`
  } finally {
    partage.value = ''
  }
}
</script>

<template>
  <section id="informer" class="bande" aria-labelledby="titre-informer">
    <div class="conteneur" :class="{ deux: !ouvertes }">
      <div v-if="!ouvertes" class="eventail" aria-hidden="true">
        <img v-for="i in EVENTAIL" :key="i" :src="`/campagnes/${i}.webp`" alt="" width="480" height="600" loading="lazy">
      </div>
      <div>
        <h2 id="titre-informer">VIH et sida : <span class="uni">est-ce</span> la même chose&nbsp;?</h2>
        <p>La question ouvre la campagne Le Relais Rouge. Regardez les affiches, puis partagez-les autour de vous.</p>
        <div class="boutons">
          <button type="button" class="bouton bouton-rouge" :aria-expanded="ouvertes" aria-controls="affiches" data-porte="informer" @click="ouvertes = !ouvertes">{{ ouvertes ? 'Replier les affiches' : 'Voir les affiches' }}</button>
          <a :href="campagnes('/inscription')" class="bouton bouton-contour" data-porte="benevole">Agir comme bénévole</a>
        </div>
      </div>
      <ul v-show="ouvertes" id="affiches">
        <li v-for="a in AFFICHES" :key="a.image"><img :src="`/campagnes/${a.image}.webp`" :alt="a.texte" width="480" height="600" loading="lazy"><button type="button" class="bouton bouton-contour" :disabled="!!partage" :aria-label="`Partager : ${a.texte}`" @click="partager(a)">Partager</button></li>
      </ul>
    </div>
  </section>
</template>

<style scoped>
p { max-width: 48ch; margin: 18px 0 26px; color: var(--texte-doux); font-size: 1.12rem; }
.uni { white-space: nowrap; }
.eventail { position: relative; width: 100%; max-width: 520px; aspect-ratio: 1.25; margin: 0 auto; }
.eventail img { position: absolute; width: 46%; height: auto; border-radius: 6px; box-shadow: 0 10px 24px rgb(20 16 12 / 0.28); }
.eventail img:nth-child(1) { left: 3%; top: 16%; transform: rotate(-8deg); }
.eventail img:nth-child(2) { left: 51%; top: 16%; transform: rotate(8deg); }
.eventail img:nth-child(3) { left: 27%; top: 6%; }
ul { display: grid; gap: 20px; margin: 36px 0 0; padding: 0; list-style: none; }
li img { display: block; width: 100%; height: auto; }
li .bouton { width: 100%; margin-top: 10px; }
@media (min-width: 560px) { ul { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (min-width: 1000px) { ul { grid-template-columns: repeat(4, minmax(0, 1fr)); } }
</style>
