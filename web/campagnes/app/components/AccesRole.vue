<script setup lang="ts">
import type { Espace, Role } from '~/types/campagnes'

// Enveloppe des écrans protégés : attend la session et mon rôle, puis affiche le contenu ou dit
// pourquoi il ne s'affiche pas. Ce n'est qu'un guide : l'API refuse elle-même ce qui n'est pas permis.
// `espaces` : un membre de l'équipe limité à d'autres espaces n'ouvre pas cet écran.
const props = defineProps<{ roles: Role[]; espaces?: Espace[] }>()
const route = useRoute()
const { moi, pret, erreurMoi, charger, utilisateur, ouvreUnDe } = useMoi()
onMounted(() => charger())
// Un membre de l'équipe lié à sa propre fiche ouvre aussi les écrans du bénévole.
const permis = computed(() => !!moi.value?.role && ouvreUnDe(props.espaces) && (
  props.roles.includes(moi.value.role) || (props.roles.includes('benevole') && moi.value.casquette_benevole)
))
</script>

<template>
  <p v-if="!pret" class="aide" role="status">Chargement…</p>
  <div v-else-if="permis && moi?.second_facteur_manquant" class="carte refus">
    <h1>Activez votre second code</h1>
    <p>
      Votre rôle ({{ moi.libelle_role }}) voit les données d'autres personnes : la connexion doit se faire avec un
      second code, donné par une application sur votre téléphone. Cela prend deux minutes.
    </p>
    <NuxtLink to="/compte#second-code" class="bouton">Activer le second code</NuxtLink>
  </div>
  <slot v-else-if="permis" />
  <div v-else class="carte refus">
    <template v-if="!utilisateur">
      <h1>Connectez-vous</h1>
      <p>Cet écran demande un compte Yasal et un accès donné par la direction de la campagne.</p>
      <NuxtLink :to="{ path: '/connexion', query: { retour: route.fullPath } }" class="bouton">Se connecter</NuxtLink>
    </template>
    <template v-else-if="erreurMoi">
      <h1>Service indisponible</h1>
      <p>{{ erreurMoi }}</p>
      <button type="button" class="bouton" @click="charger(true)">Réessayer</button>
    </template>
    <template v-else-if="!moi?.role">
      <h1>Votre espace n'est pas encore ouvert</h1>
      <p>Un compte ne donne aucun accès à lui seul : la direction de la campagne répond à votre demande.</p>
      <NuxtLink to="/demande" class="bouton">Voir ma demande</NuxtLink>
    </template>
    <template v-else>
      <h1>Écran réservé</h1>
      <p>Votre niveau d'accès ({{ moi.libelle_role }}) ne permet pas cet écran.</p>
      <NuxtLink to="/" class="bouton">Retour à l'accueil</NuxtLink>
    </template>
  </div>
</template>

<style scoped>
.refus { padding: 24px; max-width: 540px; display: grid; justify-items: start; gap: 4px; }
.refus h1 { font-size: 1.5rem; }
</style>
