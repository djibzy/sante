<script setup lang="ts">
// Le premier jour d'un bénévole : trois écrans courts (sa mission, ses réseaux, comment dire que
// c'est fait), puis plus jamais. Le choix des réseaux se change ensuite dans « Moi ».
const emit = defineEmits<{ fini: [reseaux: string[]] }>()
const etape = ref(1)
const reseaux = ref<string[]>([])
const titre = ref<HTMLElement | null>(null)

async function aller(n: number) {
  etape.value = n
  await nextTick()
  titre.value?.focus()
}
</script>

<template>
  <section class="carte accueil" aria-labelledby="titre-accueil">
    <ImageScene :scene="(['publier', 'ensemble', 'fini'] as const)[etape - 1]!" class="image" />
    <p class="aide">{{ etape }} sur 3</p>
    <template v-if="etape === 1">
      <h2 id="titre-accueil" ref="titre" tabindex="-1">Voici votre mission</h2>
      <p>Partager les messages de la campagne avec vos proches, sur votre propre compte. Une vidéo ou une affiche est prête, son texte aussi. Vous n'avez rien à écrire.</p>
      <p class="aide">Personne ne vous demandera votre mot de passe.</p>
      <button type="button" class="bouton bouton-large" @click="aller(2)">Continuer</button>
    </template>
    <template v-else-if="etape === 2">
      <h2 id="titre-accueil" ref="titre" tabindex="-1">Où publiez-vous ?</h2>
      <p>Touchez vos réseaux. Vous ne verrez que ce qui est fait pour eux.</p>
      <ChoixReseaux v-model="reseaux" legende="Mes réseaux" />
      <button type="button" class="bouton bouton-large" :disabled="!reseaux.length" @click="aller(3)">Continuer</button>
    </template>
    <template v-else>
      <h2 id="titre-accueil" ref="titre" tabindex="-1">C'est tout simple</h2>
      <ol>
        <li>Touchez « Publier » : l'appli s'ouvre avec le fichier, et le texte est déjà copié.</li>
        <li>Revenez ici et répondez « Oui, c'est publié ».</li>
        <li>Le soir, écrivez le nombre de vues.</li>
      </ol>
      <button type="button" class="bouton bouton-large" @click="emit('fini', reseaux)">Voir ma mission</button>
    </template>
  </section>
</template>

<style scoped>
.accueil { display: grid; gap: 14px; padding: 20px; margin: 14px 0; }
.accueil .image { width: calc(100% + 40px); margin: -20px -20px 0; border-radius: calc(var(--rayon) - 1px) calc(var(--rayon) - 1px) 0 0; }
.accueil p, .accueil h2 { margin: 0; }
.accueil h2 { font-size: 1.5rem; }
.accueil h2:focus { outline: none; }
.accueil ol { margin: 0; padding-left: 1.3em; display: grid; gap: 8px; }
</style>
