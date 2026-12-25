<script setup lang="ts">
// « Une collègue commande avec votre code » : le code personnel du compte, une fois une commande
// remise, et les codes de remerciement gagnés. Rien ne s'affiche si la boutique ne parraine pas.
interface Parrainage {
  pourcent: number | null
  code: string | null
  commandes: number
  remerciements: { code: string, pourcent: number, fin: string | null }[]
}
const { utilisateur, attendre } = useSession()
const { appeler } = useApiBoutique()
const { choisirCode } = usePanier()
const mien = ref<Parrainage | null>(null)
const copie = ref(false)
const applique = ref('')
const monte = ref(false)
onMounted(async () => {
  await attendre()
  if (utilisateur.value) mien.value = await appeler<Parrainage>('/api/v1/parrainage').catch(() => null)
  monte.value = true
})
const partage = computed(() => {
  if (!monte.value || !mien.value?.code) return ''
  const texte = `Je commande mes tenues chez Bibou. Avec mon code ${mien.value.code}, tu as ${mien.value.pourcent} % sur ta première commande : ${window.location.origin}`
  return `https://wa.me/?text=${encodeURIComponent(texte)}`
})
async function copier() {
  try {
    await navigator.clipboard.writeText(mien.value?.code ?? '')
    copie.value = true
  } catch {
    copie.value = false
  }
}
function utiliser(code: string) {
  choisirCode(code)
  applique.value = code
}
</script>

<template>
  <section v-if="mien && (mien.pourcent || mien.remerciements.length)" class="carte parrainage" aria-labelledby="titre-parrainage">
    <h2 id="titre-parrainage">Parrainez une collègue, un collègue</h2>
    <template v-if="mien.pourcent">
      <p>
        La personne a {{ mien.pourcent }} % sur sa première commande avec votre code. Quand sa commande lui est remise, vous recevez à votre
        tour un code de {{ mien.pourcent }} %.
      </p>
      <template v-if="mien.code">
        <p class="mon-code"><strong>{{ mien.code }}</strong></p>
        <div class="gestes">
          <a :href="partage" target="_blank" rel="noopener" class="bouton">Envoyer sur WhatsApp</a>
          <button type="button" class="bouton bouton-secondaire" @click="copier">{{ copie ? 'Code copié' : 'Copier le code' }}</button>
        </div>
        <p v-if="mien.commandes" class="aide">{{ mien.commandes }} commande{{ mien.commandes > 1 ? 's' : '' }} passée{{ mien.commandes > 1 ? 's' : '' }} avec votre code.</p>
      </template>
      <p v-else class="aide">Votre code apparaît ici dès qu'une commande passée avec ce compte vous a été remise.</p>
    </template>
    <template v-if="mien.remerciements.length">
      <h3>Vos remerciements</h3>
      <ul>
        <li v-for="r in mien.remerciements" :key="r.code">
          <span><strong>{{ r.code }}</strong> : {{ r.pourcent }} %<template v-if="r.fin">, jusqu'au {{ formaterDate(r.fin) }}</template></span>
          <NuxtLink v-if="applique === r.code" to="/panier">Voir le panier</NuxtLink>
          <button v-else type="button" class="bouton bouton-secondaire" @click="utiliser(r.code)">Utiliser au panier</button>
        </li>
      </ul>
    </template>
  </section>
</template>

<style scoped>
.parrainage { padding: 18px; display: grid; gap: 10px; margin: 18px 0; }
.parrainage h2, .parrainage h3, .parrainage p { margin: 0; }
.parrainage h2 { font-size: 1.15rem; }
.parrainage h3 { font-size: 1rem; }
.mon-code strong { display: inline-block; padding: 8px 14px; border-radius: 10px; background: var(--primaire-clair); color: var(--primaire-fonce); font-size: 1.2rem; letter-spacing: 0.04em; }
.gestes { display: flex; flex-wrap: wrap; gap: 8px; }
.parrainage ul { list-style: none; margin: 0; padding: 0; display: grid; gap: 8px; }
.parrainage li { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 8px; }
</style>
