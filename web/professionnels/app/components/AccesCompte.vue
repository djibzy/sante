<script setup lang="ts">
// Enveloppe des écrans qui demandent un compte : attend la session, puis affiche le contenu ou
// l'invitation à se connecter. « equipe » : écran réservé à l'équipe.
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
  <template v-else-if="permis">
    <!-- Conseillé tant que le serveur ne l'exige pas : un mot de passe volé n'ouvre alors rien. -->
    <p v-if="equipe && !utilisateur?.second_facteur_actif" class="alerte alerte-info rappel-code">
      <strong>Protégez cet accès.</strong> Sans second code, un mot de passe volé suffit pour entrer ici.
      <NuxtLink to="/compte#titre-code">Activer le second code</NuxtLink>
    </p>
    <slot />
  </template>
  <div v-else class="carte bloc">
    <h1>{{ equipe ? 'Espace de l\'équipe' : 'Votre espace' }}</h1>
    <p v-if="utilisateur">Ce compte n'a pas accès à cet écran.</p>
    <template v-else>
      <p>Connectez-vous pour continuer.</p>
      <NuxtLink :to="{ path: '/connexion', query: { retour: route.fullPath } }" class="bouton">Se connecter</NuxtLink>
    </template>
  </div>
</template>
