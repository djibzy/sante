<script setup lang="ts">
import type { Espace } from '~/types/campagnes'

// Ce qui attend dans cet espace, chaque ligne avec le bouton qui la règle. Rien n'attend : une ligne.
const props = defineProps<{ espace: Espace }>()
const { charge, erreur, de, charger } = useATraiter()
const taches = computed(() => de(props.espace))
// Un téléphone montre les plus urgentes ; les autres sur demande.
const AU_PLUS = 4
const tout = ref(false)
const affichees = computed(() => tout.value ? taches.value : taches.value.slice(0, AU_PLUS))
onMounted(() => charger())
defineExpose({ charger })
</script>

<template>
  <section v-if="charge || erreur" class="a-traiter" aria-label="À faire">
    <p v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</p>
    <p v-else-if="!taches.length" class="a-jour" role="status">Rien n'attend ici : tout est à jour.</p>
    <template v-else>
      <h2>À faire</h2>
      <ul>
        <li v-for="t in affichees" :key="t.texte" class="carte">
          <span><strong>{{ t.texte }}</strong><span v-if="t.detail" class="aide detail">{{ t.detail }}</span></span>
          <NuxtLink :to="t.lien" class="bouton bouton-secondaire bouton-petit" :aria-label="`${t.action} : ${t.texte}`">{{ t.action }}</NuxtLink>
        </li>
      </ul>
      <button v-if="taches.length > AU_PLUS" type="button" class="bouton bouton-discret" :aria-expanded="tout" @click="tout = !tout">
        {{ tout ? 'Montrer moins' : `Voir les ${taches.length - AU_PLUS} autres` }}
      </button>
    </template>
  </section>
</template>

<style scoped>
.a-traiter { margin-bottom: 18px; }
h2 { margin: 0 0 8px; font-size: 1.15rem; }
ul { list-style: none; margin: 0; padding: 0; display: grid; gap: 8px; }
li { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 10px 12px; }
li > span { display: grid; min-width: 0; overflow-wrap: anywhere; }
.detail { display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 2; line-clamp: 2; overflow: hidden; }
li .bouton { flex: none; }
.a-jour { margin: 0; color: var(--succes); font-weight: 650; }
.a-jour::before { content: '✓ '; }
</style>
