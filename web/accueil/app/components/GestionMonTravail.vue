<script setup lang="ts">
// Pour chaque membre de l'équipe : ses tâches, et la réponse à ce qu'il a envoyé.
const { mesTaches, mesDemandes, terminer, reprendre, lien, nomOutil } = useGestion()
const { attente, erreur, agir } = useAction()
const taches = ref<Awaited<ReturnType<typeof mesTaches>>>([])
const demandes = ref<Awaited<ReturnType<typeof mesDemandes>>>([])
const pret = ref(false)
const { utilisateur } = useSession()
// Le responsable d'un outil peut l'essayer comme ses utilisateurs ; Comptes vérifie le droit.
const gestionnaire = computed(() => utilisateur.value?.roles.some(r => /:(admin|proprietaire)$/.test(r)))
const ETATS = {
  en_attente: ['Attend l\'accord', 'pastille-attente'], approuvee: ['En ligne', 'pastille-succes'],
  renvoyee: ['À revoir', 'pastille-danger'], annulee: ['Reprise', 'pastille-attente'],
}
const lire = async () => { [taches.value, demandes.value] = await Promise.all([mesTaches(), mesDemandes()]) }
onMounted(async () => {
  await agir(lire)
  pret.value = true
})
</script>

<template>
  <div class="travail">
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <p v-if="!pret" role="status">Chargement…</p>
    <template v-else>
      <section aria-labelledby="titre-mes-taches">
        <h2 id="titre-mes-taches">Mes tâches</h2>
        <p v-if="!taches.length">Aucune tâche pour vous.</p>
        <label v-for="t in taches" :key="t.id" class="carte tache" :class="{ faite: t.fait_le }">
          <input type="checkbox" :checked="!!t.fait_le" :disabled="attente" @change="agir(async () => { await terminer(t); await lire() })">
          <span><strong>{{ t.titre }}</strong><span v-if="t.details" class="details">{{ t.details }}</span><small v-if="t.echeance">Pour le {{ formaterDate(t.echeance) }}<template v-if="enRetard(t)">, en retard</template></small></span>
        </label>
      </section>
      <section aria-labelledby="titre-mes-demandes">
        <h2 id="titre-mes-demandes">Ce que j'ai envoyé</h2>
        <p v-if="!demandes.length">Rien n'attend l'accord de la direction.</p>
        <article v-for="d in demandes" :key="d.id" class="carte demande">
          <p><span class="pastille" :class="ETATS[d.etat][1]">{{ ETATS[d.etat][0] }}</span> {{ nomOutil(d.outil) }}, {{ formaterDateHeure(d.cree_le) }}</p>
          <h3><a v-if="d.chemin" :href="lien(d)">{{ d.titre }}</a><template v-else>{{ d.titre }}</template></h3>
          <p v-if="d.motif">À revoir : {{ d.motif }}</p>
          <button v-if="d.etat === 'en_attente' && d.outil !== 'campagnes'" type="button" class="bouton bouton-discret" :disabled="attente" @click="agir(async () => { await reprendre(d); await lire() })">Reprendre ma demande</button>
        </article>
      </section>
      <VoirComme v-if="gestionnaire" />
    </template>
  </div>
</template>

<style scoped>
.travail { display: grid; gap: 36px; }
section { display: grid; gap: 14px; }
.tache { display: flex; align-items: flex-start; gap: 14px; padding: 16px 20px; background: #fff; cursor: pointer; }
.tache input { flex: none; width: 24px; height: 24px; accent-color: var(--primaire); }
.tache > span > * { display: block; }
.faite strong { text-decoration: line-through; }
.details { white-space: pre-line; }
small { color: var(--texte-doux); }
.demande { display: grid; gap: 8px; padding: 16px 20px; background: #fff; }
.demande .bouton { justify-self: start; }
h3 { margin: 0; font-size: 1.2rem; overflow-wrap: anywhere; }
h3 a { color: inherit; }
.alerte { margin: 0; }
</style>
