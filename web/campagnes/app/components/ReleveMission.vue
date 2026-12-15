<script setup lang="ts">
import type { Comptage, MissionDigitale, Offre, Releve } from '~/types/campagnes'

// Une mission digitale du bénévole : ce qu'il publie (texte validé, consignes), puis ses
// compteurs. Les compteurs sont cumulatifs : un nouveau relevé remplace le précédent, pour la
// même publication. Une capture d'écran peut être jointe en preuve ; aucun accès au compte.
const props = defineProps<{ mission: MissionDigitale; offre: Offre | null; ouverte: boolean }>()
const emit = defineEmits<{ enregistre: [] }>()
const { appeler, telecharger } = useApiCampagnes()
const champCapture = ref<HTMLInputElement | null>(null)
const texteComplet = computed(() => [props.offre?.texte_publication, props.offre?.mots_cles].filter(Boolean).join('\n\n'))
const taille = (octets: number) => octets >= 1_000_000 ? `${(octets / 1_000_000).toFixed(1).replace('.', ',')} Mo` : `${Math.max(1, Math.round(octets / 1000))} Ko`

async function obtenir(s: { id: string; nom: string }) {
  erreur.value = ''
  try {
    await telecharger(`/api/v1/fichiers/${s.id}`, s.nom)
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

async function joindreCapture() {
  const image = champCapture.value?.files?.[0]
  if (!image || !releve.value) return
  erreur.value = message.value = ''
  envoi.value = true
  try {
    const corps = new FormData()
    corps.append('fichier', image)
    await appeler<Releve>(`/api/v1/espace-benevole/digital/releves/${releve.value.id}/capture`, { method: 'POST', body: corps })
    message.value = 'Capture envoyée. La direction la verra en relisant.'
    if (champCapture.value) champCapture.value.value = ''
    emit('enregistre')
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    envoi.value = false
  }
}
const saisit = ref(false)
const erreur = ref('')
const message = ref('')
const envoi = ref(false)
const copie = ref(false)
const saisie = reactive({ jourPublie: '', heure: '', observe: '', lien: '', compteRendu: '', mesures: {} as Record<string, Comptage> })

const releve = computed(() => props.mission.releve)
const jourVenu = computed(() => props.mission.jour <= aujourdHui())
// La preuve s'envoie tant que la mission accepte les rapports, pas seulement le jour même.
const active = computed(() => props.ouverte && props.mission.statut !== 'annulee' && props.mission.rapports_ouverts)
const id = (suffixe: string) => `${props.mission.id}-${suffixe}`

function ouvrir() {
  erreur.value = message.value = ''
  const r = releve.value
  Object.assign(saisie, {
    jourPublie: r ? new Date(r.publie_le).toISOString().slice(0, 10) : props.mission.jour,
    heure: r ? new Date(r.publie_le).toISOString().slice(11, 16) : '',
    observe: maintenantLocal(),
    lien: r?.lien_publication ?? '',
    compteRendu: r?.compte_rendu ?? '',
    mesures: Object.fromEntries(props.mission.mesures.map(m => [m.cle, r?.mesures[m.cle] ?? null])),
  })
  saisit.value = true
}

async function copier() {
  try {
    await navigator.clipboard.writeText(texteComplet.value)
    copie.value = true
    setTimeout(() => (copie.value = false), 4000)
  } catch {
    erreur.value = 'La copie automatique est bloquée sur ce téléphone : sélectionnez le texte à la main.'
  }
}

async function declarer() {
  erreur.value = message.value = ''
  envoi.value = true
  try {
    await appeler<Releve>('/api/v1/espace-benevole/digital/releves', {
      method: 'POST',
      body: {
        affectation_id: props.mission.id,
        publie_le: `${saisie.jourPublie}T${saisie.heure}:00Z`,
        observe_le: instant(saisie.observe),
        lien_publication: props.mission.lien_possible ? saisie.lien.trim() : '',
        mesures: Object.fromEntries(Object.entries(saisie.mesures).filter(([, valeur]) => valeur !== null)),
        compte_rendu: saisie.compteRendu.trim(),
        revision_attendue: releve.value?.revision ?? 0,
      },
    })
    saisit.value = false
    message.value = 'Relevé enregistré. La direction le relira.'
    emit('enregistre')
  } catch (e) {
    erreur.value = messageApi(e)
    if (estConflit(e)) {
      saisit.value = false
      emit('enregistre')
    }
  } finally {
    envoi.value = false
  }
}
</script>

<template>
  <article class="carte ligne" :class="{ annulee: mission.statut === 'annulee' }">
    <header>
      <h3>{{ mission.nom_reseau }} · {{ mission.nom_format }}</h3>
      <span v-if="mission.statut === 'annulee'" class="pastille pastille-danger">Annulée</span>
      <span v-else-if="releve" class="pastille" :class="{ 'pastille-attente': releve.statut === 'soumis', 'pastille-succes': releve.statut === 'relu', 'pastille-danger': releve.statut === 'rejete' }">{{ releve.libelle_statut }}</span>
      <span v-else class="pastille pastille-accent">À publier</span>
    </header>
    <p>{{ mission.titre }} · {{ jourLong(mission.jour) }}</p>
    <p v-if="mission.statut !== 'annulee' && ouverte" class="aide fenetre">
      <template v-if="mission.rapports_ouverts">Preuves acceptées jusqu'au {{ formaterDateHeure(mission.rapports_jusquau) }}.</template>
      <template v-else>Les rapports de cette mission sont fermés depuis le {{ formaterDateHeure(mission.rapports_jusquau) }}. Votre référent peut les rouvrir.</template>
    </p>
    <BoutonAlarme v-if="active && !releve && mission.jour >= aujourdHui()" :mission-id="mission.id" :jour="mission.jour" />
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>

    <template v-if="offre && active">
      <p v-if="offre.consignes" class="aide">{{ offre.consignes }}</p>
      <template v-if="offre.texte_publication">
        <blockquote>{{ offre.texte_publication }}<template v-if="offre.mots_cles"><br>{{ offre.mots_cles }}</template></blockquote>
        <div class="boutons">
          <button type="button" class="bouton bouton-secondaire bouton-petit" @click="copier">{{ copie ? 'Texte copié' : 'Copier le texte' }}</button>
          <a v-if="offre.lien_ressource" :href="offre.lien_ressource" target="_blank" rel="noopener noreferrer">Ouvrir le visuel</a>
          <button v-for="s in offre.supports ?? []" :key="s.id" type="button" class="bouton bouton-discret" @click="obtenir(s)">
            Télécharger {{ s.type_mime.startsWith('video/') ? 'la vidéo' : s.type_mime.startsWith('image/') ? 'le visuel' : s.type_mime.startsWith('audio/') ? 'le son' : 'le fichier' }} ({{ taille(s.taille) }})
          </button>
        </div>
      </template>
      <p v-else class="alerte alerte-info" role="note">Le texte est en cours de nouvelle validation : attendez avant de publier.</p>
    </template>

    <template v-if="releve">
      <dl class="definitions">
        <div v-for="m in mission.mesures.filter(x => releve?.mesures[x.cle] !== undefined)" :key="m.cle">
          <dt>{{ m.libelle }}</dt><dd>{{ lireComptage(releve.mesures[m.cle]) }}</dd>
        </div>
      </dl>
      <p v-if="releve.compte_rendu" class="compte-rendu">{{ releve.compte_rendu }}</p>
      <p v-if="releve.capture" class="aide">📸 Capture d'écran jointe.</p>
      <div v-if="active" class="champ capture">
        <label :for="id('capture')">{{ releve.capture ? 'Remplacer la capture d\'écran' : 'Joindre une capture d\'écran de votre publication' }}</label>
        <input :id="id('capture')" ref="champCapture" type="file" accept="image/png,image/jpeg,image/webp" :disabled="envoi" @change="joindreCapture">
        <span class="aide">Une image de 5 Mo au plus. Si possible, cachez les noms et commentaires des autres personnes.</span>
      </div>
      <p class="aide">
        Compteurs observés le {{ formaterDateHeure(releve.observe_le) }}.
        <template v-if="releve.statut === 'rejete'">Non retenu : {{ releve.libelle_motif.toLowerCase() }}. Vous pouvez le corriger.</template>
        <template v-else-if="releve.statut === 'relu'">Relu par la direction.</template>
      </p>
    </template>

    <template v-if="active">
      <p v-if="!jourVenu" class="aide">Vous déclarerez vos compteurs après avoir publié, {{ jourLong(mission.jour) }}.</p>
      <div v-else-if="!saisit" class="boutons">
        <button type="button" class="bouton bouton-petit" @click="ouvrir">{{ releve ? 'Mettre à jour mes compteurs' : 'J\'ai publié : déclarer mes compteurs' }}</button>
      </div>
      <form v-else class="releve" @submit.prevent="declarer">
        <p class="rappel">Recopiez les compteurs affichés par {{ mission.nom_reseau }} pour cette publication. Laissez vide ce que vous ne voyez pas. N'écrivez rien sur la santé de quiconque.</p>
        <div class="grille-champs">
          <div class="champ">
            <label :for="id('jour-publie')">Jour de publication</label>
            <input :id="id('jour-publie')" v-model="saisie.jourPublie" type="date" required :min="mission.jour" :max="aujourdHui()" :disabled="!!releve">
            <span class="aide">Le jour prévu ({{ jourLong(mission.jour) }}) ou plus tard.</span>
          </div>
          <div class="champ">
            <label :for="id('heure')">Heure de publication</label>
            <input :id="id('heure')" v-model="saisie.heure" type="time" required :disabled="!!releve">
            <span class="aide">Heure de Bamako.</span>
          </div>
          <div class="champ">
            <label :for="id('observe')">Compteurs relevés le</label>
            <input :id="id('observe')" v-model="saisie.observe" type="datetime-local" required>
            <span class="aide">Maintenant, à l'heure de Bamako ; pas dans le futur.</span>
          </div>
          <div v-if="mission.lien_possible" class="champ large">
            <label :for="id('lien')">Lien public de votre publication</label>
            <input :id="id('lien')" v-model="saisie.lien" type="url" maxlength="1500" placeholder="https://…" :disabled="!!releve?.lien_publication">
            <span class="aide">Le lien que tout le monde peut ouvrir, sans votre mot de passe. Il évite de compter deux fois la même publication.</span>
          </div>
        </div>
        <div class="grille-champs">
          <ChampComptage v-for="m in mission.mesures" :key="m.cle" v-model="saisie.mesures[m.cle]" :identifiant="id(m.cle)" :libelle="m.libelle" />
        </div>
        <div class="champ">
          <label :for="id('compte-rendu')">Mon compte rendu (facultatif)</label>
          <textarea :id="id('compte-rendu')" v-model="saisie.compteRendu" rows="2" maxlength="200" :aria-describedby="id('compte-rendu-aide')" />
          <span :id="id('compte-rendu-aide')" class="aide">Quelques mots sur votre publication : questions reçues, ce qui a marché, une difficulté. {{ saisie.compteRendu.length }}/200. Jamais un nom, jamais une information sur la santé de quelqu'un.</span>
        </div>
        <div class="boutons">
          <button type="submit" class="bouton" :disabled="envoi">Envoyer mon relevé</button>
          <button type="button" class="bouton bouton-discret" @click="saisit = false">Fermer</button>
        </div>
      </form>
    </template>
  </article>
</template>

<style scoped>
blockquote { margin: 4px 0; padding: 8px 12px; border-left: 3px solid var(--primaire); background: var(--fond-doux); border-radius: 0 8px 8px 0; user-select: all; }
.fenetre { margin: 2px 0 6px; }
.compte-rendu { margin: 4px 0; font-style: italic; overflow-wrap: anywhere; }
.releve { border-top: 1px dashed var(--bordure); margin-top: 8px; padding-top: 12px; }
.definitions { grid-template-columns: repeat(auto-fit, minmax(min(100%, 150px), 1fr)); margin: 4px 0; }
.annulee { background: var(--fond-doux); box-shadow: none; }
</style>
