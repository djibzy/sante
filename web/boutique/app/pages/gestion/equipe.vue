<script setup lang="ts">
import type { Equipe, Membre, MetierPartenaire, Postes, RoleMembre } from '~/types/equipe'
import { METIERS_PARTENAIRE, ROLES_MEMBRE } from '~/types/equipe'

// Équipe et partenaires : la gestion ajoute une personne par son numéro (elle a d'abord créé
// son compte), choisit son rôle et son poste, le change ou le retire ; elle crée les postes et
// coche ce que chacun permet. Les droits sont vérifiés par l'API.
useSeoMeta({ title: 'Équipe et postes', robots: 'noindex' })
const { appeler } = useApiBoutique()
const { verifie, autorise, utilisateur } = useEquipe()
const { peut } = useDroits()
const equipe = ref<Equipe | null>(null)
const postes = ref<Postes | null>(null)
const erreur = ref('')
const succes = ref('')
const envoi = ref(false)
const nouveau = reactive({
  telephone: '', role: 'partenaire' as RoleMembre, metier: 'couture' as MetierPartenaire, poste: '' as string,
})
// « Tous les droits » ne se donne que par qui les a tous.
const tousLesDroits = computed(() => !!postes.value && postes.value.mes_autorisations.length === postes.value.groupes.flatMap(g => g.autorisations).length)
const postePermis = (autorisations: string[]) => autorisations.every(a => postes.value?.mes_autorisations.includes(a as never))

const actifs = computed(() => equipe.value?.membres.filter(m => m.est_actif) ?? [])
const anciens = computed(() => equipe.value?.membres.filter(m => !m.est_actif) ?? [])

async function charger() {
  if (!autorise.value) return
  try {
    ;[equipe.value, postes.value] = await Promise.all([
      appeler<Equipe>('/api/v1/admin/equipe'),
      appeler<Postes>('/api/v1/admin/postes-equipe'),
    ])
    if (!nouveau.poste && !tousLesDroits.value) nouveau.poste = postes.value.postes.find(p => postePermis(p.autorisations))?.id ?? ''
    erreur.value = ''
  } catch (e) {
    erreur.value = messageErreur(e)
  }
}

async function ajouter() {
  envoi.value = true
  succes.value = ''
  try {
    const membre = await appeler<Membre>('/api/v1/admin/equipe', {
      method: 'POST',
      body: {
        telephone: nouveau.telephone,
        role: nouveau.role,
        metier: nouveau.role === 'partenaire' ? nouveau.metier : null,
        poste_id: nouveau.role === 'gestion' ? nouveau.poste || null : null,
      },
    })
    nouveau.telephone = ''
    succes.value = `${membre.nom} est ajouté (${membre.poste_nom ?? membre.metier_libelle ?? membre.role_libelle}). Son accès s'ouvre à sa prochaine connexion, ou dans 15 minutes au plus.`
    erreur.value = ''
    await charger()
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    envoi.value = false
  }
}

async function modifier(membre: Membre, changement: Partial<Pick<Membre, 'role' | 'metier' | 'est_actif' | 'poste_id'>>) {
  envoi.value = true
  succes.value = ''
  try {
    await appeler(`/api/v1/admin/equipe/${membre.id}`, { method: 'PATCH', body: changement })
    erreur.value = ''
    await charger()
  } catch (e) {
    erreur.value = messageErreur(e)
    await charger()
  } finally {
    envoi.value = false
  }
}

const estMoi = (membre: Membre) => membre.id && utilisateur.value?.telephone === membre.telephone
watch(verifie, charger)
</script>

<template>
  <section class="conteneur equipe">
    <AccesEquipe>
      <h1>Équipe et postes</h1>
      <p class="aide">
        Ajoutez une personne de l'équipe ou un partenaire (atelier de couture, imprimeur). Elle crée
        d'abord son compte sur Bibou avec son numéro, puis vous l'ajoutez ici. Un partenaire ne voit
        que les commandes que vous lui confiez. Pour la gestion, choisissez un poste : il dit ce que
        la personne peut faire.
      </p>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="succes" class="alerte alerte-succes" role="status">{{ succes }}</div>
      <div v-if="equipe && !equipe.reliee" class="alerte alerte-info">
        La boutique n'est pas encore reliée au service des comptes : les rôles se donnent en ligne
        de commande en attendant. La mise à jour du serveur (installer.sh) la relie.
      </div>

      <form v-if="peut('equipe.membres')" class="carte bloc ajout" @submit.prevent="ajouter">
        <h2>Ajouter une personne</h2>
        <div class="champ">
          <label for="telephone-membre">Numéro de téléphone de son compte</label>
          <input id="telephone-membre" v-model="nouveau.telephone" type="tel" inputmode="tel" required placeholder="76 12 34 56">
        </div>
        <fieldset class="roles">
          <legend>Rôle</legend>
          <label v-for="r in ROLES_MEMBRE" :key="r.code" class="role" :class="{ actif: nouveau.role === r.code }">
            <input v-model="nouveau.role" type="radio" name="role" :value="r.code">
            <span><strong>{{ r.nom }}</strong><small>{{ r.aide }}</small></span>
          </label>
        </fieldset>
        <div v-if="nouveau.role === 'partenaire'" class="champ">
          <label for="metier-membre">Métier du partenaire</label>
          <select id="metier-membre" v-model="nouveau.metier">
            <option v-for="m in METIERS_PARTENAIRE" :key="m.code" :value="m.code">{{ m.nom }}</option>
          </select>
        </div>
        <div v-if="nouveau.role === 'gestion' && postes" class="champ">
          <label for="poste-membre">Poste</label>
          <select id="poste-membre" v-model="nouveau.poste">
            <option value="" :disabled="!tousLesDroits">Tous les droits</option>
            <option v-for="p in postes.postes" :key="p.id" :value="p.id" :disabled="!postePermis(p.autorisations)">{{ p.nom }}</option>
          </select>
        </div>
        <button type="submit" class="bouton" :disabled="envoi || !equipe?.reliee">Ajouter</button>
      </form>

      <h2>Aujourd'hui dans l'équipe</h2>
      <p v-if="equipe && !actifs.length" class="aide">Personne n'a encore été ajouté ici.</p>
      <ul class="membres">
        <li v-for="m in actifs" :key="m.id" class="carte membre">
          <div class="qui">
            <strong>{{ m.nom }}</strong>
            <a :href="`tel:${m.telephone}`">{{ formaterTelephone(m.telephone) }}</a>
            <span class="pastille">{{ m.metier_libelle ?? m.role_libelle }}</span>
            <span v-if="m.role === 'gestion'" class="aide">Poste : {{ m.poste_nom ?? 'tous les droits' }}</span>
            <span v-if="m.commandes_confiees" class="aide">{{ m.commandes_confiees }} commande{{ m.commandes_confiees > 1 ? 's' : '' }} en cours</span>
          </div>
          <div v-if="peut('equipe.membres')" class="actions">
            <select
              v-if="m.role === 'gestion' && postes" :value="m.poste_id ?? ''" :aria-label="`Poste de ${m.nom}`" :disabled="envoi || !!estMoi(m)"
              @change="modifier(m, { poste_id: ($event.target as HTMLSelectElement).value || null })"
            >
              <option value="" :disabled="!tousLesDroits">Tous les droits</option>
              <option v-for="p in postes.postes" :key="p.id" :value="p.id" :disabled="!postePermis(p.autorisations)">{{ p.nom }}</option>
            </select>
            <select
              :value="m.role" :aria-label="`Rôle de ${m.nom}`" :disabled="envoi || !!estMoi(m)"
              @change="modifier(m, { role: ($event.target as HTMLSelectElement).value as RoleMembre })"
            >
              <option v-for="r in ROLES_MEMBRE" :key="r.code" :value="r.code">{{ r.nom }}</option>
            </select>
            <select
              v-if="m.role === 'partenaire'" :value="m.metier ?? 'autre'" :aria-label="`Métier de ${m.nom}`" :disabled="envoi"
              @change="modifier(m, { metier: ($event.target as HTMLSelectElement).value as MetierPartenaire })"
            >
              <option v-for="x in METIERS_PARTENAIRE" :key="x.code" :value="x.code">{{ x.nom }}</option>
            </select>
            <button v-if="!estMoi(m)" type="button" class="bouton bouton-discret" :disabled="envoi" @click="modifier(m, { est_actif: false })">Retirer l'accès</button>
          </div>
        </li>
      </ul>

      <template v-if="anciens.length">
        <h2>Accès retirés</h2>
        <ul class="membres">
          <li v-for="m in anciens" :key="m.id" class="carte membre inactif">
            <div class="qui"><strong>{{ m.nom }}</strong><span class="aide">{{ m.metier_libelle ?? m.role_libelle }}</span></div>
            <div v-if="peut('equipe.membres')" class="actions">
              <button type="button" class="bouton bouton-secondaire" :disabled="envoi" @click="modifier(m, { est_actif: true })">Rendre l'accès</button>
            </div>
          </li>
        </ul>
      </template>

      <template v-if="postes">
        <h2>Postes de l'équipe</h2>
        <p class="aide">
          Créez un poste (vendeuse, responsable des devis…) et cochez ce qu'il permet : accepter les
          demandes, donner son avis sur une commande, ajouter des personnes ou créer à son tour des
          postes. Personne ne peut donner une autorisation qu'il n'a pas lui-même.
        </p>
        <PostesEquipe :postes="postes" :modifiable="peut('equipe.postes')" @change="postes = $event; charger()" />
      </template>
    </AccesEquipe>
  </section>
</template>

<style scoped>
.equipe { padding-top: 20px; }
.equipe h2 { font-size: 1.1rem; margin: 20px 0 10px; }
.bloc { padding: 18px; }
.ajout h2 { margin-top: 0; }
.roles { border: 0; padding: 0; margin: 12px 0; display: grid; gap: 8px; }
.roles legend { font-weight: 650; margin-bottom: 6px; }
.role { display: flex; gap: 10px; align-items: flex-start; padding: 10px 12px; border: 1.5px solid var(--bordure); border-radius: 10px; cursor: pointer; }
.role.actif { border-color: var(--primaire); background: var(--primaire-clair); }
.role input { margin-top: 4px; }
.role span { display: grid; gap: 2px; }
.role small { color: var(--texte-doux); }
.membres { list-style: none; margin: 0; padding: 0; display: grid; gap: 10px; }
.membre { padding: 14px 16px; display: flex; flex-wrap: wrap; gap: 12px; align-items: center; justify-content: space-between; }
.membre.inactif { opacity: 0.75; }
.qui { display: grid; gap: 2px; justify-items: start; }
.actions { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
.actions select { min-height: 44px; padding: 0 10px; border: 1.5px solid var(--bordure); border-radius: 10px; font: inherit; }
</style>
