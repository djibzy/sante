<script setup lang="ts">
import type { Campagne, Contenu, Plan, Referentiel, TableauDigital } from '~/types/campagnes'

// « Lancer la journée » : la mission digitale du jour en un écran. Le texte prévu ce jour au
// calendrier (« Contenus »), validé sur place s'il ne l'est pas encore, puis envoyé aux bénévoles
// sur les mêmes réseaux que le dernier plan. Les pages « Contenus » et « Publications » restent
// là pour les cas particuliers (programmer une heure, plusieurs textes, consignes par réseau).
const props = defineProps<{ campagne: Campagne; reference: string }>()
const emit = defineEmits<{ lance: [] }>()
const { appeler } = useApiCampagnes()
const { referentiel, chargerReferentiel } = useReferentiel()

const tableau = ref<TableauDigital | null>(null)
const contenus = ref<Contenu[]>([])
const erreur = ref('')
const envoi = ref(false)
const choisi = ref('') // id du contenu retenu pour aujourd'hui
const reseaux = ref<string[]>([]) // « reseau|format »
const medecin = reactive({ relu: false, nom: '' })
const jour = aujourdHui()

async function charger() {
  erreur.value = ''
  try {
    const [t, c] = await Promise.all([
      appeler<TableauDigital>(`/api/v1/campagnes/${props.reference}/digital`),
      appeler<Contenu[]>(`/api/v1/campagnes/${props.reference}/contenus`),
      chargerReferentiel(),
    ])
    tableau.value = t
    contenus.value = c
    preparer()
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

const planDuJour = computed<Plan | null>(() => tableau.value?.plans.find(p => p.jour === jour) ?? null)
/** Le dernier plan avant aujourd'hui : ses réseaux, ses consignes et son mode de choix sont repris. */
const modele = computed<Plan | null>(() => [...(tableau.value?.plans ?? [])]
  .filter(p => p.jour < jour)
  .sort((a, b) => b.jour.localeCompare(a.jour))[0] ?? null)

// Les textes qu'on peut proposer : ceux qui ont un texte, celui prévu aujourd'hui d'abord.
const candidats = computed(() => contenus.value
  .filter(c => c.texte_publication)
  .sort((a, b) => Number(b.prevu_le === jour) - Number(a.prevu_le === jour)
    || Number(b.approuve) - Number(a.approuve)
    || (a.prevu_le ?? '9999').localeCompare(b.prevu_le ?? '9999')))
const contenu = computed(() => contenus.value.find(c => c.id === choisi.value) ?? null)

// Sans plan précédent : un format courant par canal de la campagne.
const FORMAT_HABITUEL: Record<string, string> = {
  tiktok: 'video', instagram: 'reel', facebook: 'reel', whatsapp: 'statut', snapchat: 'story', youtube: 'short',
}
const sansAccent = (texte: string) => texte.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()

function reseauxParDefaut(ref: Referentiel): string[] {
  if (modele.value) return modele.value.offres.map(o => `${o.reseau}|${o.format}`)
  const canaux = props.campagne.canaux.map(sansAccent).join(' ')
  return ref.reseaux
    .filter(r => canaux.includes(sansAccent(r.nom)) || canaux.includes(r.cle))
    .map((r) => {
      const formats = Object.keys(r.formats)
      const format = formats.includes(FORMAT_HABITUEL[r.cle] ?? '') ? FORMAT_HABITUEL[r.cle]! : formats[0]!
      return `${r.cle}|${format}`
    })
}

function preparer() {
  choisi.value = candidats.value[0]?.id ?? ''
  if (referentiel.value) reseaux.value = reseauxParDefaut(referentiel.value)
  montres.value = [...reseaux.value]
}

/** Toutes les paires réseau et format possibles, celles des canaux de la campagne d'abord. */
const possibles = computed(() => (referentiel.value?.reseaux ?? []).flatMap(r => Object.keys(r.formats).map(f => ({
  cle: `${r.cle}|${f}`, libelle: `${r.nom} · ${referentiel.value?.formats[f] ?? f}`,
}))))
const voirTous = ref(false)
// Les réseaux proposés d'office restent affichés, cochés ou non ; les autres sur demande.
const montres = ref<string[]>([])
const affiches = computed(() => voirTous.value ? possibles.value : possibles.value.filter(p => montres.value.includes(p.cle)))
const nomReseau = (cle: string) => referentiel.value?.reseaux.find(r => r.cle === cle)?.nom ?? cle

const aValider = computed(() => !!contenu.value && !contenu.value.approuve)
const medecinExige = computed(() => aValider.value && props.campagne.relecture_clinique_requise)
const pret = computed(() => !!contenu.value && reseaux.value.length > 0
  && (!medecinExige.value || (medecin.relu && medecin.nom.trim().length > 0)))

/** Valide la version actuelle du texte, si besoin, et rend le contenu à jour. */
async function validerSiBesoin(c: Contenu): Promise<Contenu> {
  if (c.approuve) return c
  return await appeler<Contenu>(`/api/v1/contenus/${c.id}/validation`, {
    method: 'POST',
    body: {
      valide_direction: true,
      valide_medical: props.campagne.relecture_clinique_requise ? medecin.relu : false,
      relecteur: props.campagne.relecture_clinique_requise ? medecin.nom.trim() : '',
      reference: c.reference || `Validation du ${jourLong(jour)}, au lancement de la journée`,
      revision_attendue: c.revision,
    },
  })
}

async function lancer() {
  if (!contenu.value || !pret.value) return
  erreur.value = ''
  envoi.value = true
  try {
    const c = await validerSiBesoin(contenu.value)
    const consignes = new Map((modele.value?.offres ?? []).map(o => [`${o.reseau}|${o.format}`, o.consignes]))
    const multiple = modele.value?.mode_choix === 'multiple'
    await appeler(`/api/v1/campagnes/${props.reference}/digital/plans`, {
      method: 'POST',
      body: {
        jour,
        mode_choix: multiple ? 'multiple' : 'unique',
        max_choix: multiple ? Math.min(modele.value?.max_choix ?? 1, reseaux.value.length) : 1,
        statut: 'publie',
        ouvre_le: null,
        ferme_le: null,
        offres: reseaux.value.map((paire) => {
          const [reseau, format] = paire.split('|') as [string, string]
          return {
            titre: `Publier sur ${nomReseau(reseau)}`, reseau, format,
            consignes: consignes.get(paire) ?? '', lien_ressource: c.lien,
            contenu_id: c.id, contenu_version: c.version,
          }
        }),
      },
    })
    await charger()
    emit('lance')
  } catch (e) {
    erreur.value = messageApi(e)
    await charger()
  } finally {
    envoi.value = false
  }
}

/** Un plan du jour resté en brouillon : l'envoyer tel quel. */
async function publier(p: Plan) {
  erreur.value = ''
  envoi.value = true
  try {
    await appeler(`/api/v1/plans-digitaux/${p.id}`, {
      method: 'PUT',
      body: {
        jour: p.jour, fin: p.fin, mode_choix: p.mode_choix, max_choix: p.max_choix, statut: 'publie', revision_attendue: p.revision,
        ouvre_le: p.ouvre_le, ferme_le: p.ferme_le, rapports_jusquau: p.rapports_choisis,
        offres: p.offres.map(o => ({
          id: o.id, titre: o.titre, reseau: o.reseau, format: o.format, consignes: o.consignes,
          lien_ressource: o.lien_ressource, contenu_id: o.contenu_id, contenu_version: o.contenu_version,
        })),
      },
    })
    await charger()
    emit('lance')
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    envoi.value = false
  }
}

const heure = (iso: string | null) => (iso ? new Date(iso).toISOString().slice(11, 16).replace(':', ' h ') : '')
const dansLaCampagne = computed(() => (!props.campagne.debut_le || props.campagne.debut_le <= jour)
  && (!props.campagne.fin_le || jour <= props.campagne.fin_le))

onMounted(charger)
</script>

<template>
  <div v-if="campagne.ouverte && dansLaCampagne" class="carte fiche lancer">
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <p v-if="!tableau && !erreur" class="aide" role="status">Chargement…</p>

    <template v-else-if="tableau && planDuJour">
      <template v-if="planDuJour.statut === 'brouillon'">
        <h2>La mission du jour est prête, mais pas encore envoyée</h2>
        <p class="aide">{{ planDuJour.offres.map(o => `${o.nom_reseau} · ${o.nom_format}`).join(', ') }}</p>
        <button type="button" class="bouton" :disabled="envoi" @click="publier(planDuJour)">Envoyer aux bénévoles</button>
      </template>
      <p v-else-if="planDuJour.etat === 'programme'" class="alerte alerte-info" role="status">
        La mission du jour est envoyée : les bénévoles la verront à {{ heure(planDuJour.ouvre_le) }}.
      </p>
      <p v-else-if="planDuJour.etat === 'ouvert'" class="alerte alerte-succes" role="status">
        La mission du jour est lancée : les bénévoles peuvent la prendre<template v-if="estAujourdHui(planDuJour.fermeture)"> jusqu'à {{ heure(planDuJour.fermeture) }}</template>
        ({{ planDuJour.offres.map(o => o.nom_reseau).filter((n, i, t) => t.indexOf(n) === i).join(', ') }}).
        Preuves acceptées jusqu'au {{ formaterDateHeure(planDuJour.rapports_jusquau) }}.
      </p>
      <p v-else class="aide">
        La mission du jour est fermée aux nouveaux choix.
        <template v-if="planDuJour.rapports_ouverts">Les preuves sont acceptées jusqu'au {{ formaterDateHeure(planDuJour.rapports_jusquau) }}.</template>
      </p>
    </template>

    <template v-else-if="tableau">
      <h2>Lancer la journée</h2>
      <p class="aide">Rien n'est encore envoyé aux bénévoles aujourd'hui. Vérifiez le texte, puis lancez.</p>

      <p v-if="!candidats.length" class="alerte alerte-info" role="note">
        Aucun texte n'est encore écrit pour cette campagne.
        <NuxtLink :to="`/campagnes/${reference}/contenus`">Écrire le texte du jour</NuxtLink>
      </p>

      <template v-else>
        <h3>1. Le texte que les bénévoles vont publier</h3>
        <div class="champ">
          <label for="lancer-texte" class="visuellement-cache">Texte du jour</label>
          <select id="lancer-texte" v-model="choisi">
            <option v-for="c in candidats" :key="c.id" :value="c.id">
              {{ c.titre }}{{ c.prevu_le === jour ? ' (prévu aujourd\'hui)' : c.prevu_le ? ` (prévu le ${jourLong(c.prevu_le)})` : '' }}{{ c.approuve ? '' : ' · à valider' }}
            </option>
          </select>
        </div>
        <blockquote v-if="contenu">{{ contenu.texte_publication }}</blockquote>
        <p v-if="contenu?.lien" class="aide">Support remis avec le texte : <a :href="contenu.lien" target="_blank" rel="noopener noreferrer">{{ contenu.lien }}</a></p>

        <div v-if="aValider" class="a-valider">
          <p>
            <strong>Ce texte n'est pas encore validé.</strong>
            En lançant, vous confirmez qu'il est juste et qu'il peut être publié tel quel.
          </p>
          <template v-if="medecinExige">
            <p class="aide">Cette campagne demande qu'un médecin ou un autre professionnel de santé relise chaque texte.</p>
            <label class="case">
              <input v-model="medecin.relu" type="checkbox">
              <span>Un professionnel de santé a relu et approuvé ce texte.</span>
            </label>
            <div class="champ">
              <label for="lancer-medecin">Son nom</label>
              <input id="lancer-medecin" v-model="medecin.nom" maxlength="120" placeholder="Dr …">
            </div>
          </template>
        </div>

        <h3>2. Où publier</h3>
        <p class="aide">{{ modele ? `Les mêmes réseaux que le ${jourLong(modele.jour)}.` : 'Les réseaux de la campagne.' }} Chaque bénévole en choisit {{ modele?.mode_choix === 'multiple' ? 'un ou plusieurs' : 'un' }}.</p>
        <div class="reseaux">
          <label v-for="p in affiches" :key="p.cle" class="case">
            <input v-model="reseaux" type="checkbox" :value="p.cle">
            <span>{{ p.libelle }}</span>
          </label>
        </div>
        <button type="button" class="bouton bouton-discret" @click="voirTous = !voirTous">{{ voirTous ? 'Masquer les autres réseaux' : 'Ajouter un autre réseau' }}</button>

        <div class="boutons">
          <button type="button" class="bouton" :disabled="envoi || !pret" @click="lancer">
            {{ envoi ? 'Envoi…' : aValider ? 'Valider le texte et lancer la mission' : 'Lancer la mission du jour' }}
          </button>
        </div>
        <p class="aide">Pour programmer une heure ou écrire des consignes par réseau : <NuxtLink :to="`/campagnes/${reference}/digital`">Programmation → Calendrier</NuxtLink>.</p>
      </template>
    </template>
  </div>
</template>

<style scoped>
.lancer { border-left: 4px solid var(--primaire); margin-bottom: 1.2rem; }
.lancer h2 { margin: 0 0 4px; font-size: 1.25rem; }
.lancer h3 { font-size: 1rem; margin: 1rem 0 0.4rem; }
blockquote { margin: 6px 0; padding: 8px 12px; border-left: 3px solid var(--primaire); background: var(--fond-doux); border-radius: 0 8px 8px 0; white-space: pre-line; }
.a-valider { margin-top: 8px; padding: 10px 12px; border: 1px dashed var(--bordure); border-radius: var(--rayon); display: grid; gap: 6px; }
.a-valider p { margin: 0; }
.a-valider .champ { max-width: 360px; }
.reseaux { display: flex; flex-wrap: wrap; gap: 6px 16px; margin-bottom: 4px; }
.case { display: inline-flex; gap: 6px; align-items: center; }
.boutons { margin-top: 12px; }
</style>
