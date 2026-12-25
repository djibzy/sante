<script setup lang="ts">
// Les dates qui comptent pour les soignants : une offre se prépare d'un geste, rien ne part tout
// seul. Le 5 et le 12 mai sont fixes ; la rentrée et les fins de stage changent selon les écoles.
const emit = defineEmits<{ preparer: [offre: { code: string, libelle: string, debut: string, fin: string }] }>()
interface Moment { nom: string, code: string, libelle: string, debut: [number, number], fin: [number, number], aPreciser?: boolean }
const MOMENTS: Moment[] = [
  { nom: 'Journée internationale des sages-femmes', code: 'SAGEFEMME', libelle: 'Bonne fête aux sages-femmes', debut: [5, 1], fin: [5, 5] },
  { nom: 'Journée internationale des infirmières et infirmiers', code: 'INFIRMIER', libelle: 'Bonne fête aux infirmières et infirmiers', debut: [5, 8], fin: [5, 12] },
  { nom: 'Fin des stages', code: 'DIPLOME', libelle: 'Bravo pour la fin de votre stage', debut: [7, 1], fin: [7, 31], aPreciser: true },
  { nom: 'Rentrée des écoles de santé', code: 'RENTREE', libelle: 'Bonne rentrée aux étudiants en santé', debut: [10, 1], fin: [10, 31], aPreciser: true },
]
const iso = (annee: number, [mois, jour]: [number, number]) => `${annee}-${String(mois).padStart(2, '0')}-${String(jour).padStart(2, '0')}`
const aVenir = computed(() => {
  const aujourdHui = new Date().toISOString().slice(0, 10)
  const annee = Number(aujourdHui.slice(0, 4))
  return MOMENTS.map((m) => {
    const a = iso(annee, m.fin) >= aujourdHui ? annee : annee + 1
    return { ...m, code: `${m.code}${a}`, debut: iso(a, m.debut), fin: iso(a, m.fin) }
  }).sort((x, y) => x.debut.localeCompare(y.debut))
})
</script>

<template>
  <section class="carte dates" aria-labelledby="titre-dates">
    <h2 id="titre-dates">Les prochaines dates pour une offre</h2>
    <ul>
      <li v-for="m in aVenir" :key="m.code">
        <span>
          <strong>{{ m.nom }}</strong>
          <small>Du {{ formaterDate(m.debut) }} au {{ formaterDate(m.fin) }}<template v-if="m.aPreciser">, dates à ajuster selon les écoles</template></small>
        </span>
        <button type="button" class="bouton bouton-secondaire" :aria-label="`Préparer un code : ${m.nom}`" @click="emit('preparer', { code: m.code, libelle: m.libelle, debut: m.debut, fin: m.fin })">Préparer un code</button>
      </li>
    </ul>
    <p class="aide">Une bannière dans <NuxtLink to="/gestion/vitrine">Vitrine</NuxtLink> annonce l'offre sur le site.</p>
  </section>
</template>

<style scoped>
.dates { padding: 16px; display: grid; gap: 10px; margin: 16px 0; }
.dates h2, .dates p { margin: 0; }
.dates h2 { font-size: 1.1rem; }
.dates ul { list-style: none; margin: 0; padding: 0; display: grid; gap: 10px; }
.dates li { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 6px 14px; }
.dates strong, .dates small { display: block; }
.dates small { color: var(--texte-doux); }
</style>
