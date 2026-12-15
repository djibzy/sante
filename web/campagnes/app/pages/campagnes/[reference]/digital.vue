<script setup lang="ts">
import type { Objectif, Plan, TableauDigital } from '~/types/campagnes'

// Missions digitales : le plan du jour (les publications proposées), les cibles et la synthèse.
// Ce sont des déclarations de bénévoles sur leurs propres publications : aucune connexion aux
// réseaux. « Déclaré » n'est pas « relu ».
const { reference, campagne, chargerCampagne, erreurCampagne } = useCampagne()
useSeoMeta({ title: 'Digital', robots: 'noindex' })
const { appeler } = useApiCampagnes()
const { quandPret, pilote, a } = useMoi()
const { referentiel, chargerReferentiel } = useReferentiel()
const tableau = ref<TableauDigital | null>(null)
const erreur = ref('')
const message = ref('')
const envoi = ref(false)
const edite = ref<string | null>(null) // id du plan, « nouveau » ou rien
const cibles = ref(false)
const modele = ref<Plan | null>(null) // le plan copié par « Copier pour un autre jour »

/** Le premier jour après celui du modèle qui n'a pas encore de plan, dans la campagne. */
const jourLibre = computed(() => {
  if (!modele.value) return null
  const pris = new Set((tableau.value?.plans ?? []).map(p => p.jour))
  const jour = new Date(`${modele.value.jour}T00:00:00Z`)
  for (let i = 0; i < 60; i++) {
    jour.setUTCDate(jour.getUTCDate() + 1)
    const texte = jour.toISOString().slice(0, 10)
    if (campagne.value?.fin_le && texte > campagne.value.fin_le) return null
    if (!pris.has(texte)) return texte
  }
  return null
})

async function charger() {
  try {
    tableau.value = await appeler<TableauDigital>(`/api/v1/campagnes/${reference.value}/digital`)
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

async function ecrire(action: () => Promise<unknown>, fait: string) {
  erreur.value = message.value = ''
  envoi.value = true
  try {
    await action()
    message.value = fait
    edite.value = null
    cibles.value = false
    await charger()
  } catch (e) {
    erreur.value = messageApi(e)
    if (estConflit(e)) {
      edite.value = null
      await charger()
    }
  } finally {
    envoi.value = false
  }
}

const enregistrerPlan = (corps: Record<string, unknown>) => ecrire(
  () => edite.value === 'nouveau'
    ? appeler(`/api/v1/campagnes/${reference.value}/digital/plans`, { method: 'POST', body: corps })
    : appeler(`/api/v1/plans-digitaux/${edite.value}`, { method: 'PUT', body: corps }),
  corps.statut === 'publie' ? 'Plan publié : les bénévoles peuvent choisir.' : 'Plan enregistré.',
)

/** « le 14/12 à 18:00 », à l'heure du Mali (UTC). */
function instantCourt(iso: string) {
  const d = new Date(iso)
  const deux = (n: number) => String(n).padStart(2, '0')
  return `le ${deux(d.getUTCDate())}/${deux(d.getUTCMonth() + 1)} à ${deux(d.getUTCHours())}:${deux(d.getUTCMinutes())}`
}

/** Publier ou fermer un plan tel qu'il est. */
const changerStatut = (p: Plan, statut: Plan['statut']) => ecrire(
  () => appeler(`/api/v1/plans-digitaux/${p.id}`, {
    method: 'PUT',
    body: {
      jour: p.jour, fin: p.fin, mode_choix: p.mode_choix, max_choix: p.max_choix, statut, revision_attendue: p.revision,
      ouvre_le: p.ouvre_le, ferme_le: p.ferme_le, rapports_jusquau: p.rapports_choisis,
      offres: p.offres.map(o => ({
        id: o.id, titre: o.titre, reseau: o.reseau, format: o.format, consignes: o.consignes,
        lien_ressource: o.lien_ressource, contenu_id: o.contenu_id, contenu_version: o.contenu_version,
      })),
    },
  }),
  statut === 'publie' ? 'Plan publié : les bénévoles peuvent choisir.' : 'Plan fermé : plus de nouveau choix.',
)

/** L'accord du propriétaire sur une mission envoyée par une direction. */
const accorder = (p: Plan, accepte: boolean) => ecrire(
  () => appeler(`/api/v1/plans-digitaux/${p.id}/accord`, { method: 'POST', body: { accepte, revision_attendue: p.revision } }),
  accepte ? 'Mission publiée : les bénévoles peuvent la prendre.' : 'Mission renvoyée en brouillon à son auteur.',
)

const enregistrerCibles = (objectifs: Objectif[]) => ecrire(
  () => appeler(`/api/v1/campagnes/${reference.value}/digital/objectifs`, { method: 'PUT', body: { objectifs } }),
  'Cibles enregistrées.',
)

function ouvrir(plan: string, copie: Plan | null = null) {
  erreur.value = message.value = ''
  cibles.value = false
  modele.value = copie
  edite.value = plan
  // La copie s'ouvre en haut de la liste : on y emmène l'écran.
  if (copie) nextTick(() => document.getElementById('plan-nouveau')?.scrollIntoView({ block: 'start' }))
}

quandPret(async () => {
  await Promise.all([chargerCampagne(), charger()])
  try {
    await chargerReferentiel()
  } catch (e) {
    erreur.value = messageApi(e)
  }
}, COORDINATION)
</script>

<template>
  <section class="conteneur">
    <AccesRole :roles="COORDINATION">
      <EnteteCampagne :campagne="campagne" :reference="reference" :erreur="erreurCampagne" />
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>

      <template v-if="tableau?.synthese">
        <h2>Synthèse</h2>
        <div class="tuiles">
          <div class="carte tuile"><span class="chiffre">{{ tableau.synthese.missions.choisies }}</span><span>mission{{ tableau.synthese.missions.choisies > 1 ? 's' : '' }} choisie{{ tableau.synthese.missions.choisies > 1 ? 's' : '' }}</span></div>
          <div class="carte tuile"><span class="chiffre">{{ tableau.synthese.missions.declarees }}</span><span>relevé{{ tableau.synthese.missions.declarees > 1 ? 's' : '' }} déclaré{{ tableau.synthese.missions.declarees > 1 ? 's' : '' }}</span></div>
          <NuxtLink :to="`/campagnes/${reference}/releves`" class="carte tuile">
            <span class="chiffre">{{ tableau.synthese.missions.a_relire }}</span><span>à relire</span>
          </NuxtLink>
          <div class="carte tuile"><span class="chiffre">{{ tableau.synthese.missions.relues }}</span><span>relu{{ tableau.synthese.missions.relues > 1 ? 's' : '' }}</span></div>
        </div>
        <div class="carte fiche">
          <TableauSynthese :lignes="tableau.synthese.lignes" legende="Compteurs digitaux : cible, déclaré, relu" />
          <p class="aide">{{ tableau.synthese.avertissement }}</p>
          <div v-if="campagne?.ouverte && !cibles" class="boutons">
            <button type="button" class="bouton bouton-discret" @click="cibles = true; edite = null">Fixer les cibles</button>
          </div>
        </div>
        <FormulaireObjectifs v-if="cibles && referentiel" :objectifs="tableau.objectifs ?? []" :referentiel="referentiel" :envoi="envoi" @enregistrer="enregistrerCibles" />
      </template>

      <div class="entete-page">
        <h2>Plans du jour</h2>
        <button v-if="pilote && campagne?.ouverte && edite !== 'nouveau'" type="button" class="bouton" @click="ouvrir('nouveau')">Composer un plan</button>
      </div>
      <p v-if="tableau && !tableau.pilotage" class="rappel">Vous voyez les plans publiés. La direction compose les plans et relit les relevés.</p>
      <FormulairePlan
        v-if="edite === 'nouveau' && referentiel && tableau" id="plan-nouveau" :key="modele?.id ?? 'vide'" :plan="null" :modele="modele" :jour-propose="jourLibre" :referentiel="referentiel"
        :contenus="tableau.contenus_valides ?? []" :debut="campagne?.debut_le ?? null" :fin="campagne?.fin_le ?? null"
        :envoi="envoi" @enregistrer="enregistrerPlan" @fermer="edite = null"
      />
      <p v-if="tableau && !tableau.plans.length" class="aide">Aucun plan{{ tableau.pilotage ? '' : ' publié' }} pour le moment.</p>
      <div class="liste-cartes">
        <template v-for="p in tableau?.plans ?? []" :key="p.id">
          <FormulairePlan
            v-if="edite === p.id && referentiel && tableau" :plan="p" :referentiel="referentiel"
            :contenus="tableau.contenus_valides ?? []" :debut="campagne?.debut_le ?? null" :fin="campagne?.fin_le ?? null"
            :envoi="envoi" @enregistrer="enregistrerPlan" @fermer="edite = null"
          />
          <article v-else class="carte ligne">
            <header>
              <h3>{{ p.fin ? `Du ${jourLong(p.jour)} au ${jourLong(p.fin)}` : jourLong(p.jour) }}</h3>
              <span class="pastille" :class="{ 'pastille-succes': p.etat === 'ouvert', 'pastille-accent': p.etat === 'programme' || p.etat === 'a_valider', 'pastille-attente': p.etat === 'brouillon' || p.etat === 'ferme' }">{{ p.libelle_etat }}</span>
            </header>
            <p v-if="tableau?.pilotage && p.libelle_auteur" class="aide">Publiée par : {{ p.libelle_auteur.toLowerCase() }}<template v-if="p.statut === 'a_valider'"> · attend l'accord du propriétaire</template></p>
            <p v-if="tableau?.pilotage" class="aide">Preuves acceptées jusqu'au {{ instantCourt(p.rapports_jusquau).replace(/^le /, '') }}</p>
            <p v-if="p.ouvre_le || p.ferme_le" class="aide">
              <template v-if="p.ouvre_le">Ouvre {{ instantCourt(p.ouvre_le) }}</template><template v-if="p.ouvre_le && p.ferme_le"> · </template><template v-if="p.ferme_le">Ferme {{ instantCourt(p.ferme_le) }}</template>
            </p>
            <p class="aide">{{ p.mode_choix === 'unique' ? 'Une offre par bénévole' : `Jusqu'à ${p.max_choix} offres par bénévole` }}</p>
            <ul class="offres">
              <li v-for="o in p.offres" :key="o.id">
                <strong>{{ o.nom_reseau }} · {{ o.nom_format }}</strong> – {{ o.titre }}
                <span v-if="tableau?.pilotage" class="aide"> · {{ o.contenu_titre }}<template v-if="!o.contenu_valide"> (texte à revalider : il n'est plus remis)</template></span>
                <blockquote v-if="o.texte_publication">{{ o.texte_publication }}</blockquote>
              </li>
            </ul>
            <div v-if="pilote && campagne?.ouverte" class="boutons">
              <button type="button" class="bouton bouton-discret" @click="ouvrir(p.id)">Modifier</button>
              <button type="button" class="bouton bouton-discret" @click="ouvrir('nouveau', p)">Copier pour un autre jour</button>
              <button v-if="p.statut === 'brouillon'" type="button" class="bouton bouton-secondaire bouton-petit" :disabled="envoi" @click="changerStatut(p, 'publie')">Publier</button>
              <template v-if="p.statut === 'a_valider' && a('proprietaire')">
                <button type="button" class="bouton bouton-petit" :disabled="envoi" @click="accorder(p, true)">Donner mon accord et publier</button>
                <button type="button" class="bouton bouton-discret" :disabled="envoi" @click="accorder(p, false)">Renvoyer à son auteur</button>
              </template>
              <button v-if="p.statut === 'publie'" type="button" class="bouton bouton-discret" :disabled="envoi" @click="changerStatut(p, 'ferme')">Fermer aux nouveaux choix</button>
              <button v-if="p.statut === 'ferme'" type="button" class="bouton bouton-discret" :disabled="envoi" @click="changerStatut(p, 'publie')">Rouvrir</button>
              <BoutonSupprimer
                :envoi="envoi" question="Supprimer ce plan ?"
                @confirmer="ecrire(() => appeler(`/api/v1/plans-digitaux/${p.id}`, { method: 'DELETE' }), 'Plan supprimé.')"
              />
            </div>
          </article>
        </template>
      </div>
    </AccesRole>
  </section>
</template>

<style scoped>
h2 { margin-top: 1.2rem; }
.entete-page h2 { margin: 0; }
.entete-page { margin-top: 1.4rem; }
.offres { margin: 4px 0 0; padding-left: 1.1em; display: grid; gap: 6px; }
blockquote { margin: 4px 0 0; padding: 6px 10px; border-left: 3px solid var(--primaire); background: var(--fond-doux); border-radius: 0 8px 8px 0; }
.tuile .chiffre { font-size: 1.6rem; }
</style>
