<script setup lang="ts">
import type { PromotionEquipe } from '~/types/formation'

useSeoMeta({ title: 'Promotions', robots: 'noindex' })
const { appeler } = useApiFormation()
const { estGestionnaire } = useEquipe()
const promotions = ref<PromotionEquipe[] | null>(null)
const erreur = ref('')
const envoi = ref(false)
const ouvert = ref(false)
const nouveauPack = ref(false)
const PACK = { titre: 'Pack examen', filiere: 'Toutes filières', annee: 3, prix_fcfa: 5000, duree_jours: 90 }
const fichePack = reactive({ ...PACK })
const actives = computed(() => promotions.value?.filter(p => !p.archivee_le) ?? [])
const groupes = computed(() => [
  { titre: 'Staffs', liste: actives.value.filter(p => p.genre === 'communaute') },
  { titre: 'Classes', liste: actives.value.filter(p => p.genre === 'classe') },
  { titre: 'Packs', liste: actives.value.filter(p => p.genre === 'pack') },
].filter(g => g.liste.length))
const archivees = computed(() => promotions.value?.filter(p => p.archivee_le) ?? [])
const VIDE = { ecole: '', filiere: '', annee: 1, classe: '', lien_telegram: '' }
const fiche = reactive({ ...VIDE })

async function charger() {
  try {
    promotions.value = await appeler<PromotionEquipe[]>('/api/v1/equipe/promotions')
  } catch (e) {
    erreur.value = messageErreur(e)
  }
}

async function creer(chemin: string, body: Record<string, unknown>) {
  erreur.value = ''
  envoi.value = true
  try {
    const creee = await appeler<PromotionEquipe>(chemin, { method: 'POST', body })
    await navigateTo(`/equipe/promotions/${creee.id}`)
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    envoi.value = false
  }
}
</script>

<template>
  <section class="conteneur">
    <AccesCompte equipe @pret="charger">
      <div class="entete-page">
        <h1>Promotions et packs</h1>
        <div v-if="estGestionnaire && !ouvert && !nouveauPack" class="boutons">
          <NuxtLink to="/equipe/communaute" class="bouton bouton-secondaire">Communauté et staffs</NuxtLink>
          <NuxtLink to="/equipe/membres" class="bouton bouton-secondaire">Équipe et rôles</NuxtLink>
          <NuxtLink to="/equipe/abonnements" class="bouton bouton-secondaire">Écoles abonnées</NuxtLink>
          <NuxtLink to="/equipe/reglages" class="bouton bouton-secondaire">Réglages</NuxtLink>
          <button type="button" class="bouton bouton-secondaire" @click="nouveauPack = true">Nouveau pack</button>
          <button type="button" class="bouton" @click="ouvert = true">Nouvelle promotion</button>
        </div>
      </div>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>

      <TableauDeBord v-if="estGestionnaire && !ouvert && !nouveauPack" />

      <form v-if="ouvert" class="carte bloc" @submit.prevent="creer('/api/v1/equipe/promotions', { ...fiche })">
        <h2>Nouvelle promotion</h2>
        <div class="grille-champs">
          <div class="champ"><label for="ecole">École</label><input id="ecole" v-model="fiche.ecole" required minlength="2" maxlength="160"></div>
          <div class="champ"><label for="filiere">Filière</label><input id="filiere" v-model="fiche.filiere" required minlength="2" maxlength="120" placeholder="Soins infirmiers"></div>
          <div class="champ">
            <label for="annee">Année</label>
            <select id="annee" v-model.number="fiche.annee"><option :value="1">1re année</option><option :value="2">2e année</option><option :value="3">3e année</option></select>
          </div>
          <div class="champ"><label for="classe">Classe ou groupe (facultatif)</label><input id="classe" v-model="fiche.classe" maxlength="60"></div>
        </div>
        <div class="champ">
          <label for="lien">Lien du groupe Telegram (facultatif)</label>
          <input id="lien" v-model="fiche.lien_telegram" type="url" placeholder="https://t.me/+…" pattern="https://t\.me/.+">
          <span class="aide">Seuls les étudiants acceptés le voient. Vous pourrez l'ajouter plus tard.</span>
        </div>
        <div class="boutons">
          <button type="submit" class="bouton" :disabled="envoi">Créer la promotion</button>
          <button type="button" class="bouton bouton-discret" @click="ouvert = false">Annuler</button>
        </div>
      </form>

      <form v-if="nouveauPack" class="carte bloc" @submit.prevent="creer('/api/v1/equipe/packs', { ...fichePack })">
        <h2>Nouveau pack</h2>
        <p>Un pack se vend à chaque étudiant, avec ou sans école. Il ne sera pas encore en vente : écrivez d'abord ses examens blancs et ses exercices. Tout se change ensuite.</p>
        <div class="grille-champs">
          <div class="champ"><label for="pack-titre">Nom du pack</label><input id="pack-titre" v-model="fichePack.titre" required minlength="3" maxlength="120"></div>
          <div class="champ"><label for="pack-filiere">Filière</label><input id="pack-filiere" v-model="fichePack.filiere" required minlength="2" maxlength="120"></div>
          <div class="champ"><label for="pack-prix">Prix (FCFA)</label><input id="pack-prix" v-model.number="fichePack.prix_fcfa" type="number" min="0" max="100000000" required></div>
          <div class="champ"><label for="pack-duree">Durée de l'accès (jours)</label><input id="pack-duree" v-model.number="fichePack.duree_jours" type="number" min="1" max="730" required></div>
        </div>
        <div class="boutons">
          <button type="submit" class="bouton" :disabled="envoi">Créer le pack</button>
          <button type="button" class="bouton bouton-discret" @click="nouveauPack = false">Annuler</button>
        </div>
      </form>

      <p v-if="!promotions && !erreur" class="aide" role="status">Chargement…</p>
      <p v-else-if="promotions && !promotions.length && !ouvert && !nouveauPack">Aucune promotion pour le moment.</p>
      <section v-for="g in groupes" :key="g.titre">
        <h2>{{ g.titre }}</h2>
        <div class="liste-cartes">
          <article v-for="p in g.liste" :key="p.id" class="carte bloc promotion">
            <div>
              <h3><NuxtLink :to="`/equipe/promotions/${p.id}`">{{ nomPromotion(p) }}</NuxtLink></h3>
              <p v-if="p.genre === 'pack'" class="aide">{{ p.filiere }} · {{ p.prix_fcfa ? formaterFcfa(p.prix_fcfa) : 'Gratuit' }} · {{ p.acceptes }} accès</p>
              <p v-else class="aide">{{ p.ecole }}<template v-if="p.genre === 'classe'"> · code {{ p.code }}</template> · {{ p.acceptes }} étudiant{{ p.acceptes > 1 ? 's' : '' }}</p>
            </div>
            <span v-if="p.declarations" class="pastille pastille-accent">{{ compter(p.declarations, 'paiement') }} à vérifier</span>
            <span v-else-if="p.en_attente" class="pastille pastille-accent">{{ p.en_attente }} {{ p.genre === 'pack' ? 'en attente de paiement' : 'à vérifier' }}</span>
            <span v-else-if="!p.est_ouverte" class="pastille pastille-attente">{{ p.genre === 'pack' ? 'Pas en vente' : 'Inscriptions fermées' }}</span>
          </article>
        </div>
      </section>
      <details v-if="archivees.length" class="carte bloc">
        <summary>Années archivées ({{ archivees.length }})</summary>
        <ul><li v-for="p in archivees" :key="p.id"><NuxtLink :to="`/equipe/promotions/${p.id}`">{{ nomPromotion(p) }}, {{ p.ecole }}</NuxtLink></li></ul>
      </details>
    </AccesCompte>
  </section>
</template>

<style scoped>
.promotion { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 8px; margin: 0; }
summary { cursor: pointer; font-weight: 650; }
.promotion h3, .promotion p { margin: 0; }
</style>
