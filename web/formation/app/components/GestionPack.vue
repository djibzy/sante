<script setup lang="ts">
import type { InscriptionEquipe, Paiement, PromotionEquipe, SaisiePaiement } from '~/types/formation'

// Un pack, côté équipe : ses réglages, les paiements à noter, les accès ouverts.
const props = defineProps<{ pack: PromotionEquipe, inscriptions: InscriptionEquipe[], envoi: boolean }>()
const emit = defineEmits<{ agir: [action: () => Promise<string>] }>()
const { appeler } = useApiFormation()
const paiements = ref<Paiement[]>([])
const reglages = ref(false)
const paye = ref('') // l'inscription dont on note le paiement
const fiche = reactive({
  titre: props.pack.titre, description: props.pack.description, prix_fcfa: props.pack.prix_fcfa ?? 0,
  duree_jours: props.pack.duree_jours ?? 90, comment_payer: props.pack.comment_payer,
})

const chargerPaiements = async () => {
  paiements.value = await appeler<Paiement[]>(`/api/v1/equipe/promotions/${props.pack.id}/paiements`)
}
onMounted(() => emit('agir', async () => { await chargerPaiements(); return '' }))

const attente = computed(() => props.inscriptions.filter(i => i.statut === 'en_attente'))
const clients = computed(() => props.inscriptions.filter(i => i.statut !== 'en_attente'))
const noms = computed(() => Object.fromEntries(props.inscriptions.map(i => [i.id, i.nom])))
const recu = computed(() => paiements.value.filter(p => !p.annule_le).reduce((t, p) => t + p.montant_fcfa, 0))
const expire = (i: InscriptionEquipe) => !!i.expire_le && new Date(i.expire_le) <= new Date()

const regler = (body: Record<string, unknown>, suite: string) => emit('agir', async () => {
  await appeler(`/api/v1/equipe/packs/${props.pack.id}`, { method: 'PATCH', body })
  reglages.value = false
  return suite
})
const payer = (i: InscriptionEquipe, body: SaisiePaiement) => emit('agir', async () => {
  const { expire_le: fin } = await appeler<InscriptionEquipe>(`/api/v1/equipe/inscriptions/${i.id}/paiements`, { method: 'POST', body: { ...body } })
  paye.value = ''
  await chargerPaiements()
  return `Paiement noté : l'accès de ${i.nom} est ouvert jusqu'au ${formaterDate(fin!)}.`
})
const annuler = (p: Paiement) => emit('agir', async () => {
  await appeler(`/api/v1/equipe/paiements/${p.id}/annulation`, { method: 'POST' })
  await chargerPaiements()
  return 'Paiement annulé. Les jours donnés sont repris.'
})
const retirer = (i: InscriptionEquipe) => emit('agir', async () => {
  await appeler(`/api/v1/equipe/inscriptions/${i.id}/decision`, { method: 'POST', body: { statut: 'refusee' } })
  return `L'accès de ${i.nom} est retiré.`
})
</script>

<template>
  <div>
    <section class="carte bloc" aria-labelledby="titre-vente">
      <h2 id="titre-vente">{{ pack.est_ouverte ? 'En vente' : 'Pas encore en vente' }}</h2>
      <p><strong>{{ pack.prix_fcfa ? formaterFcfa(pack.prix_fcfa) : 'Gratuit' }}</strong> pour {{ compter(pack.duree_jours ?? 0, 'jour') }} · {{ formaterFcfa(recu) }} reçus</p>
      <form v-if="reglages" @submit.prevent="regler({ ...fiche }, 'Réglages enregistrés.')">
        <div class="grille-champs">
          <div class="champ"><label for="pack-titre">Nom du pack</label><input id="pack-titre" v-model="fiche.titre" required minlength="3" maxlength="120"></div>
          <div class="champ"><label for="pack-prix">Prix (FCFA)</label><input id="pack-prix" v-model.number="fiche.prix_fcfa" type="number" min="0" max="100000000" required></div>
          <div class="champ"><label for="pack-duree">Durée de l'accès (jours)</label><input id="pack-duree" v-model.number="fiche.duree_jours" type="number" min="1" max="730" required></div>
        </div>
        <p class="aide">Un nouveau prix ou une nouvelle durée vaut pour les prochains paiements.</p>
        <div class="champ"><label for="pack-description">Description</label><textarea id="pack-description" v-model="fiche.description" rows="3" maxlength="1000" /></div>
        <div class="champ"><label for="pack-payer">Comment payer</label><textarea id="pack-payer" v-model="fiche.comment_payer" rows="3" maxlength="1000" /><span class="aide">Montré à l'étudiant après sa demande : le numéro où envoyer l'argent, et le nom qui s'affichera.</span></div>
        <div class="boutons">
          <button type="submit" class="bouton" :disabled="envoi">Enregistrer</button>
          <button type="button" class="bouton bouton-discret" @click="reglages = false">Annuler</button>
        </div>
      </form>
      <div v-else class="boutons">
        <button type="button" class="bouton bouton-secondaire" @click="reglages = true">Prix et réglages</button>
        <button type="button" class="bouton" :class="{ 'bouton-discret': pack.est_ouverte }" :disabled="envoi" @click="regler({ est_ouverte: !pack.est_ouverte }, pack.est_ouverte ? 'Le pack n\'est plus en vente. Les accès payés restent ouverts.' : 'Le pack est en vente.')">
          {{ pack.est_ouverte ? 'Arrêter la vente' : 'Mettre en vente' }}
        </button>
      </div>
    </section>

    <section v-if="attente.length" class="carte bloc" aria-labelledby="titre-attente">
      <h2 id="titre-attente">En attente de paiement ({{ attente.length }})</h2>
      <p class="aide">Vérifiez que l'argent est bien arrivé avant de noter un paiement.</p>
      <ul class="lignes">
        <li v-for="i in attente" :key="i.id">
          <span><strong>{{ i.nom }}</strong><br><span class="aide">{{ i.pseudonyme }} · {{ formaterDateHeure(i.cree_le) }}</span></span>
          <FormulairePaiement v-if="paye === i.id" :montant="pack.prix_fcfa ?? 0" :envoi="envoi" :nom="i.nom" bouton="Noter et ouvrir l'accès" @enregistrer="payer(i, $event)" @annuler="paye = ''" />
          <span v-else class="boutons">
            <button type="button" class="bouton" :aria-label="`Paiement reçu de ${i.nom}`" @click="paye = i.id">Paiement reçu</button>
            <button type="button" class="bouton bouton-discret danger" :disabled="envoi" :aria-label="`Refuser ${i.nom}`" @click="retirer(i)">Refuser</button>
          </span>
        </li>
      </ul>
    </section>

    <section v-if="clients.length" class="carte bloc" aria-labelledby="titre-clients">
      <h2 id="titre-clients">Accès</h2>
      <ul class="lignes">
        <li v-for="i in clients" :key="i.id">
          <span><strong>{{ i.nom }}</strong><br>
            <span class="aide">{{ i.statut === 'refusee' ? 'Retiré' : `${expire(i) ? 'Terminé le' : 'Jusqu\'au'} ${formaterDate(i.expire_le!)}` }}</span></span>
          <FormulairePaiement v-if="paye === i.id" :montant="pack.prix_fcfa ?? 0" :envoi="envoi" :nom="i.nom" bouton="Noter et prolonger" @enregistrer="payer(i, $event)" @annuler="paye = ''" />
          <span v-else class="boutons">
            <button type="button" class="bouton bouton-secondaire" :aria-label="`Prolonger ${i.nom}`" @click="paye = i.id">Prolonger</button>
            <button v-if="i.statut === 'acceptee'" type="button" class="bouton bouton-discret danger" :disabled="envoi" :aria-label="`Retirer l'accès de ${i.nom}`" @click="retirer(i)">Retirer</button>
          </span>
        </li>
      </ul>
    </section>

    <details v-if="paiements.length" class="carte bloc">
      <summary>Paiements notés ({{ paiements.length }})</summary>
      <ListePaiements :paiements="paiements" :noms="noms" :envoi="envoi" @annuler="annuler" />
    </details>
  </div>
</template>

<style scoped>
.lignes { list-style: none; margin: 0; padding: 0; }
.lignes li { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 8px; padding: 10px 0; border-top: 1px solid var(--bordure); }
.lignes li form { flex: 1 1 100%; }
summary { cursor: pointer; font-weight: 650; }
</style>
