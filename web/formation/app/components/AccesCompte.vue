<script setup lang="ts">
// Enveloppe des écrans qui demandent un compte : attend la session, puis affiche le contenu ou
// l'invitation à se connecter. « equipe » : écran réservé à l'équipe de Formation.
const props = defineProps<{ equipe?: boolean }>()
const emit = defineEmits<{ pret: [] }>()
const route = useRoute()
const { utilisateur, attendre } = useSession()
const { autorise } = useEquipe()
const secondCodeExige = useSecondCodeExige()
const verifie = ref(false)
const permis = computed(() => !!utilisateur.value && (!props.equipe || autorise.value))

onMounted(async () => {
  await attendre()
  verifie.value = true
  if (permis.value) emit('pret')
})
</script>

<template>
  <p v-if="!verifie" class="aide" role="status">Chargement…</p>
  <CharteSecondCodeExige v-else-if="permis && equipe && secondCodeExige" />
  <slot v-else-if="permis" />
  <div v-else class="carte bloc">
    <h1>{{ equipe ? 'Espace de l\'équipe' : 'Votre espace' }}</h1>
    <p v-if="utilisateur">Ce compte n'a pas accès à cet écran.</p>
    <template v-else>
      <p>Connectez-vous pour continuer.</p>
      <NuxtLink :to="{ path: '/connexion', query: { retour: route.fullPath } }" class="bouton">Se connecter</NuxtLink>
    </template>
  </div>
</template>
