<script setup lang="ts">
// Enveloppe des écrans qui demandent un compte : attend la session, puis affiche le contenu ou
// l'invitation à se connecter. « equipe » : écran réservé à l'équipe du marché.
const props = defineProps<{ equipe?: boolean, titre: string, invitation?: string }>()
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
  <CharteSecondCodeExige v-else-if="permis && secondCodeExige" />
  <slot v-else-if="permis" />
  <div v-else class="carte bloc">
    <h1>{{ titre }}</h1>
    <p v-if="utilisateur">Ce compte n'a pas accès à cet écran.</p>
    <template v-else>
      <p>{{ invitation ?? 'Connectez-vous pour continuer.' }}</p>
      <div class="boutons">
        <NuxtLink :to="{ path: '/connexion', query: { retour: route.fullPath } }" class="bouton">Se connecter</NuxtLink>
        <NuxtLink :to="{ path: '/inscription', query: { retour: route.fullPath } }" class="bouton bouton-secondaire">Créer un compte</NuxtLink>
      </div>
    </template>
  </div>
</template>
