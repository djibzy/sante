<script setup lang="ts">
import type { Appareil } from '../composables/useSession'

// « Mon compte » : les appareils connectés, et en déconnecter un (téléphone perdu ou prêté).
const { appareils, deconnecterAppareil } = useSession()
const liste = ref<Appareil[]>()
const erreur = ref('')
const message = ref('')
const attente = ref(false)
const autres = computed(() => (liste.value ?? []).filter(a => !a.actuel))
const quand = (iso: string) => new Date(iso).toLocaleString('fr-FR', { day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' })

async function agir(action: () => Promise<string>) {
  erreur.value = message.value = ''
  attente.value = true
  try {
    const suite = await action()
    liste.value = await appareils()
    message.value = suite
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    attente.value = false
  }
}
const couper = (a?: Appareil) => agir(async () => {
  await deconnecterAppareil(a?.id)
  return a ? `${a.nom} : déconnecté. L'accès se ferme en 15 minutes au plus.` : 'Vos autres appareils sont déconnectés. Leur accès se ferme en 15 minutes au plus.'
})
onMounted(() => agir(async () => ''))
</script>

<template>
  <div class="appareils">
    <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <p v-if="!liste && !erreur" class="aide">Chargement…</p>
    <ul v-if="liste">
      <li v-for="a in liste" :key="a.id">
        <span><strong>{{ a.nom }}</strong><br><span class="aide">{{ a.actuel ? 'Cet appareil' : `Vu le ${quand(a.vu_le)}` }}</span></span>
        <button v-if="!a.actuel" type="button" class="bouton bouton-discret" :disabled="attente" :aria-label="`Déconnecter ${a.nom}, vu le ${quand(a.vu_le)}`" @click="couper(a)">Déconnecter</button>
      </li>
    </ul>
    <p v-if="autres.length" class="aide">Vous ne reconnaissez pas un appareil ? Déconnectez-le, puis changez votre mot de passe.</p>
    <button v-if="autres.length > 1" type="button" class="bouton bouton-secondaire" :disabled="attente" @click="couper()">Déconnecter tous les autres</button>
  </div>
</template>

<style scoped>
.appareils { display: grid; gap: 10px; justify-items: start; width: 100%; }
.appareils p { margin: 0; }
ul { width: 100%; margin: 0; padding: 0; list-style: none; }
li { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px; min-height: 60px; padding: 8px 0; border-top: 1px solid var(--bordure); }
li:first-child { border-top: 0; }
</style>
