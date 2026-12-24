<script setup lang="ts">
// En haut de page, juste après la création du compte : confirmer son numéro. « Plus tard » est
// permis, sauf si l'installation l'exige (NUMERO_EXIGE). Rien ne paraît si aucun code ne peut
// partir, ni par SMS ni dans Telegram.
const { utilisateur, vientDeSInscrire, etatNumero } = useSession()
const visible = ref(false)
const exige = ref(false)
const fait = ref(false)
const chemin = useRoute()
const ailleurs = computed(() => chemin.path !== '/mon-compte') // « Mon compte » le demande déjà

watch(() => utilisateur.value?.id, async (compte) => {
  visible.value = false
  if (import.meta.server || !compte || utilisateur.value?.telephone_verifie) return
  try {
    const etat = await etatNumero()
    exige.value = etat.exige
    visible.value = !etat.confirme && (etat.par_sms || etat.par_telegram) && (etat.exige || vientDeSInscrire.value)
  } catch {
    // Le service ne répond pas : on ne gêne pas la personne pour cela.
  }
}, { immediate: true })
function fermer() {
  visible.value = vientDeSInscrire.value = false
}
</script>

<template>
  <section v-if="visible && ailleurs" class="demande" aria-labelledby="titre-numero-demande">
    <div>
      <h2 id="titre-numero-demande">{{ fait ? 'Merci' : 'Confirmez votre numéro' }}</h2>
      <CharteNumero @confirme="fait = true" />
      <button v-if="fait || !exige" type="button" class="bouton bouton-discret" @click="fermer">{{ fait ? 'Fermer' : 'Plus tard' }}</button>
    </div>
  </section>
</template>

<style scoped>
.demande { padding: 18px 16px; background: var(--primaire-clair); color: var(--texte); }
.demande > div { max-width: 560px; margin: 0 auto; display: grid; gap: 10px; justify-items: start; }
.demande h2 { margin: 0; }
@media print { .demande { display: none; } }
</style>
