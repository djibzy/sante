<script setup lang="ts">
// Le haut d'une carte de mission de terrain : son image, et le jour posé dessus, à lire d'abord.
const props = defineProps<{ titre: string; nature: string; jour: string | null; couleur?: string | null }>()
const date = computed(() => props.jour ? jourLong(props.jour).split(' ') : null)
</script>

<template>
  <div class="visuel">
    <ImageScene :scene="sceneDeMission(titre, nature)" :couleur="couleur" />
    <span v-if="date" class="jour" aria-hidden="true">
      <span>{{ date[0]!.slice(0, 3) }}.</span><strong>{{ date[1] }}</strong><span>{{ date[2] }}</span>
    </span>
    <!-- « Activité de terrain » va de soi : seuls une formation ou un direct se disent. -->
    <span v-if="!/terrain/i.test(nature)" class="nature">{{ nature }}</span>
  </div>
</template>

<style scoped>
.visuel { position: relative; overflow: hidden; border-radius: calc(var(--rayon) - 1px) calc(var(--rayon) - 1px) 0 0; }
.jour {
  position: absolute; right: 12px; top: 12px; display: grid; justify-items: center; min-width: 54px; padding: 6px 8px;
  border-radius: 12px; background: var(--surface); box-shadow: var(--ombre); font-size: 0.78rem; font-weight: 650; line-height: 1.15;
}
.jour strong { font-family: var(--police-titres); font-size: 1.5rem; line-height: 1; color: var(--primaire-fonce); }
.nature {
  position: absolute; left: 12px; bottom: 12px; padding: 4px 12px; border-radius: 999px;
  background: var(--banco); color: var(--coton); font-size: 0.82rem; font-weight: 650;
}
</style>
