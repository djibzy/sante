<script setup lang="ts">
// Toujours la dernière ligne du pied de page : le logo, « Bibou by Yasal » (comme « Facebook from
// Meta »), puis le copyright. Le nom mène à l'accueil du site, « Yasal » à celui de Yasal Santé.
// Sans « nom », la page est à Yasal Santé elle-même. Prend les couleurs du pied de page (foncé).
defineProps<{ nom?: string, logo?: string, sansLienYasal?: boolean }>()
const { racine } = useOutils()
const accueilYasal = computed(() => racine)
const annee = new Date().getFullYear()
</script>

<template>
  <div class="signature-yasal">
    <p class="signature-marque">
      <template v-if="nom">
        <NuxtLink to="/" class="signature-nom">
          <img v-if="logo" :src="logo" :alt="nom" width="78" height="32" class="signature-logo">
          <template v-else>
            <img src="/marque/yasal-sante-icone.png" alt="" width="26" height="26">
            <strong>{{ nom }}</strong>
          </template>
        </NuxtLink>
        <span><span lang="en">by</span>&nbsp;<a v-if="accueilYasal && !sansLienYasal" :href="accueilYasal">Yasal</a><strong v-else>Yasal</strong></span>
      </template>
      <NuxtLink v-else to="/" class="signature-nom">
        <img src="/marque/yasal-sante-blanc.png" alt="Yasal Santé" width="108" height="32">
      </NuxtLink>
    </p>
    <p>© {{ annee }} Yasal Santé</p>
  </div>
</template>

<style scoped>
.signature-yasal {
  display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 0 12px;
  width: 100%; margin-top: 14px; padding-top: 6px; border-top: 1px solid rgb(255 255 255 / 18%); font-size: 0.82rem;
}
.signature-yasal p { margin: 0; }
.signature-marque { display: flex; align-items: center; gap: 6px; font-size: 0.95rem; }
.signature-yasal a { display: inline-flex; align-items: center; gap: 8px; min-height: 44px; color: #fff; }
.signature-marque span a { font-weight: 700; text-underline-offset: 3px; }
.signature-yasal .signature-nom { text-decoration: none; }
.signature-nom:hover strong { text-decoration: underline; }
.signature-logo { height: 32px; width: auto; }
</style>
