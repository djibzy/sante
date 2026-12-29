<script setup lang="ts">
// L'espace de gestion. La direction (rôle « admin ») y voit ce qui attend son accord, ce qui est à
// vérifier, les brouillons, les tâches et ce que chacun publie seul ; un membre de l'équipe, ses
// tâches et ses demandes. Tout droit se vérifie dans chaque service, jamais ici.
useSeoMeta({ title: 'Espace de gestion, Yasal Santé', robots: 'noindex' })

const { utilisateur, attendre, connexion } = useSession()
const { espace, aApprouver, toutLire } = useGestion()
const secondCodeExige = useSecondCodeExige()
const { attente, erreur, agir } = useAction()
const pret = ref(false)
const direction = computed(() => !!utilisateur.value?.roles.includes('admin'))
const ONGLETS = [{ cle: 'traiter', nom: 'À traiter' }, { cle: 'taches', nom: 'Tâches' }, { cle: 'equipe', nom: 'Équipe' }, { cle: 'voir-comme', nom: 'Voir comme' }] as const
const onglet = ref<typeof ONGLETS[number]['cle']>('traiter')

const acces = reactive({ telephone: '', motDePasse: '', code: '', codeDemande: false })
const seConnecter = () => agir(async () => {
  try {
    await connexion(acces.telephone, acces.motDePasse, acces.codeDemande ? acces.code : undefined)
  } catch (e) {
    if (secondFacteurAttendu(e)) acces.codeDemande = true
    if (secondFacteurAttendu(e) !== 'requis') throw e
    return
  }
  acces.motDePasse = acces.code = ''
})

// À l'ouverture, à la connexion, et quand le second code vient d'être activé.
watch([() => pret.value && direction.value, secondCodeExige], ([ouvre, exige]) => {
  if (ouvre && !exige) void agir(toutLire)
})
onMounted(async () => {
  await attendre()
  pret.value = true
})
</script>

<template>
  <div class="page">
    <CharteBandeauEssai />
    <EnTete />
    <main class="conteneur ecran">
      <p v-if="!pret" role="status">Chargement…</p>
      <CharteSecondCodeExige v-else-if="utilisateur && secondCodeExige" />

      <template v-else-if="utilisateur">
        <div class="titre">
          <h1>Espace de gestion</h1>
          <button v-if="direction" type="button" class="bouton bouton-discret" :disabled="attente" @click="agir(toutLire)">Actualiser</button>
        </div>
        <template v-if="direction">
          <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
          <p v-if="!espace && attente" role="status">Chargement…</p>
          <template v-if="espace">
            <nav class="onglets" aria-label="Espace de gestion">
              <button v-for="o in ONGLETS" :key="o.cle" type="button" :aria-current="onglet === o.cle ? 'page' : undefined" @click="onglet = o.cle">{{ o.nom }}<span v-if="o.cle === 'traiter' && aApprouver.length" class="nombre">{{ aApprouver.length }}</span></button>
            </nav>
            <GestionATraiter v-if="onglet === 'traiter'" />
            <GestionTaches v-else-if="onglet === 'taches'" />
            <GestionEquipe v-else-if="onglet === 'equipe'" />
            <VoirComme v-else />
          </template>
        </template>
        <GestionMonTravail v-else />
      </template>

      <section v-else class="carte bloc">
        <h1>Espace de gestion</h1>
        <p>Réservé à l'équipe. Connectez-vous pour continuer.</p>
        <form @submit.prevent="seConnecter">
          <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
          <div class="champ"><label for="telephone">Votre numéro de téléphone</label><input id="telephone" v-model="acces.telephone" type="tel" inputmode="tel" autocomplete="tel" required></div>
          <div class="champ"><label for="mot-de-passe">Votre mot de passe</label><input id="mot-de-passe" v-model="acces.motDePasse" type="password" autocomplete="current-password" required></div>
          <CharteChampSecondFacteur v-if="acces.codeDemande" v-model="acces.code" />
          <button type="submit" class="bouton" :disabled="attente">Se connecter</button>
        </form>
      </section>
    </main>
    <PiedAccueil />
  </div>
</template>

<style scoped>
.page { min-height: 100vh; display: flex; flex-direction: column; }
main { flex: 1; }
.ecran { max-width: 920px; padding-block: 28px 64px; }
h1 { font-size: 1.9rem; }
.ecran :deep(h2) { display: flex; align-items: center; gap: 10px; font-size: 1.5rem; }
.ecran :deep(.nombre) { display: inline-grid; place-items: center; min-width: 1.7em; padding: 0 0.45em; border-radius: 999px; background: var(--primaire); color: #fff; font: 700 0.9rem/1.7 var(--police); }
.titre { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px; margin-bottom: 14px; }
.titre .bouton { padding: 0; }
.onglets { display: flex; overflow-x: auto; gap: 6px; margin-bottom: 28px; border-bottom: 1px solid var(--bordure); }
.onglets button { flex: none; display: inline-flex; align-items: center; gap: 8px; min-height: 48px; padding: 0 14px; border: 0; border-bottom: 3px solid transparent; background: none; color: inherit; font: inherit; font-weight: 650; cursor: pointer; }
.onglets [aria-current] { border-color: var(--primaire); color: var(--primaire-fonce); }
.bloc { display: grid; gap: 14px; max-width: 720px; padding: 20px; background: #fff; }
.bloc .champ { margin: 0; }
.bloc .bouton { justify-self: start; }
form { display: grid; gap: 14px; }
</style>
