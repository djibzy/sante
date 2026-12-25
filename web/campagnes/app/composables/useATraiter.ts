import type { RouteLocationRaw } from 'vue-router'
import type { Espace, Moyens, PointDuJour, PublicationsDuJour, TableauDuJour } from '~/types/campagnes'

/** Une chose à faire : l'espace qui la règle, et le bouton qui y mène. */
export interface Tache { espace: Espace; n: number; texte: string; detail?: string; lien: RouteLocationRaw; action: string }

/**
 * Ce qui attend dans une campagne, rangé par espace. La vue d'ensemble du propriétaire et chaque
 * espace lisent la même liste ; seules les lignes de mes espaces sont demandées à l'API.
 */
export function useATraiter() {
  const { reference, campagne } = useCampagne()
  const { appeler } = useApiCampagnes()
  const { moi, pilote, ouvre } = useMoi()
  const tableau = ref<TableauDuJour | null>(null)
  const jour = ref<PublicationsDuJour | null>(null)
  const point = ref<PointDuJour | null>(null)
  const moyens = ref<Moyens | null>(null)
  const charge = ref(false)
  const erreur = ref('')

  async function charger(avecDetail = false) {
    const base = `/api/v1/campagnes/${reference.value}`
    const quotidien = ouvre('publications') || ouvre('benevoles')
    try {
      [tableau.value, point.value, jour.value, moyens.value] = await Promise.all([
        quotidien ? appeler<TableauDuJour>(`${base}/tableau-du-jour`) : null,
        pilote.value ? appeler<PointDuJour>(`${base}/pilotage`) : null,
        avecDetail && quotidien && campagne.value?.mode !== 'physique' ? appeler<PublicationsDuJour>(`${base}/publications-du-jour`) : null,
        avecDetail && pilote.value && ouvre('budget') ? appeler<Moyens>(`${base}/moyens`) : null,
      ])
      charge.value = true
    } catch (e) {
      erreur.value = messageApi(e)
    }
  }

  const pluriel = (n: number, un: string, plusieurs = `${un}s`) => `${n} ${n > 1 ? plusieurs : un}`
  // Deux titres suffisent pour s'y retrouver ; la page liée montre le reste.
  const citer = (titres: string[], total = titres.length) =>
    titres.slice(0, 2).join(' ; ') + (total > 2 ? ` ; et ${pluriel(total - 2, 'autre')}` : '')

  const taches = computed<Tache[]>(() => {
    const ref_ = reference.value
    const vers = (r: Rubrique, query = {}) => adresseRubrique(ref_, r, query)
    const budget = adressePage(ref_, 'budget')
    const liste: Tache[] = []
    const t = tableau.value
    if (t) {
      const { digital: d, terrain, benevoles } = t
      liste.push(
        // Seul qui gère les accès peut répondre à une demande : personne d'autre ne la voit ici.
        { espace: 'benevoles', n: moi.value?.gere_les_acces ? t.demandes : 0, texte: pluriel(t.demandes, 'personne veut devenir bénévole', 'personnes veulent devenir bénévoles'), lien: `/acces?onglet=demandes&campagne=${ref_}`, action: 'Répondre' },
        { espace: 'publications', n: d.jours_sans_plan.length, texte: `${pluriel(d.jours_sans_plan.length, 'jour')} sans publication prévue cette semaine`, lien: `${adressePage(ref_, 'publications')}#publier`, action: 'Programmer' },
        { espace: 'publications', n: pilote.value ? d.releves_a_relire : 0, texte: pluriel(d.releves_a_relire, 'chiffre déclaré à confirmer', 'chiffres déclarés à confirmer'), lien: vers('releves'), action: 'Confirmer' },
        { espace: 'benevoles', n: d.preuves_manquantes, texte: `${pluriel(d.preuves_manquantes, 'publication')} sans preuve depuis 7 jours`, detail: pluriel(d.benevoles_sans_preuve, 'bénévole'), lien: vers('niveaux', { tri: 'relancer' }), action: 'Relancer' },
        { espace: 'benevoles', n: d.preuves_manquantes ? 0 : benevoles.a_relancer, texte: `${pluriel(benevoles.a_relancer, 'bénévole')} à relancer`, lien: vers('niveaux', { tri: 'relancer' }), action: 'Relancer' },
        { espace: 'benevoles', n: terrain.presences_a_noter, texte: `Présences à noter pour ${pluriel(terrain.presences_a_noter, 'activité passée', 'activités passées')}`, lien: vers('presences'), action: 'Noter' },
      )
    }
    const { activites, contenus, actions, moyens: m, signalements = 0, risques = 0 } = point.value ?? {}
    // Qui n'a pas le cadrage valide les textes depuis les publications.
    const textes: Espace = ouvre('cadrage') ? 'cadrage' : 'publications'
    if (contenus) {
      liste.push(
        { espace: textes, n: contenus.a_valider, texte: pluriel(contenus.a_valider, 'texte à valider', 'textes à valider'), lien: vers('textes'), action: 'Valider' },
        { espace: textes, n: contenus.en_retard, texte: pluriel(contenus.en_retard, 'texte prévu et pas encore diffusé', 'textes prévus et pas encore diffusés'), lien: vers('textes'), action: 'Voir' },
      )
    }
    if (activites) {
      liste.push(
        { espace: 'benevoles', n: activites.sans_autorisation.length, texte: pluriel(activites.sans_autorisation.length, 'lieu sans autorisation', 'lieux sans autorisation'), detail: citer(activites.sans_autorisation.map(a => a.titre)), lien: vers('activites'), action: 'Ouvrir' },
        { espace: 'benevoles', n: activites.a_preparer.length, texte: pluriel(activites.a_preparer.length, 'activité à préparer sous 7 jours', 'activités à préparer sous 7 jours'), detail: citer(activites.a_preparer.map(a => a.titre)), lien: vers('activites'), action: 'Préparer' },
      )
    }
    if (actions) {
      liste.push(
        { espace: 'cadrage', n: actions.nombre_en_retard, texte: pluriel(actions.nombre_en_retard, 'action du plan en retard', 'actions du plan en retard'), detail: citer(actions.en_retard.map(a => a.titre), actions.nombre_en_retard), lien: vers('plan'), action: 'Mettre à jour' },
        { espace: 'cadrage', n: actions.bloquees.length, texte: pluriel(actions.bloquees.length, 'action bloquée', 'actions bloquées'), detail: citer(actions.bloquees.map(a => `${a.titre} (${a.blocage})`)), lien: vers('plan'), action: 'Débloquer' },
      )
    }
    liste.push(
      { espace: 'benevoles', n: signalements, texte: pluriel(signalements, 'signalement à traiter', 'signalements à traiter'), lien: vers('signalements'), action: 'Traiter' },
      { espace: 'cadrage', n: risques, texte: pluriel(risques, 'risque à traiter', 'risques à traiter'), lien: vers('plan'), action: 'Voir' },
    )
    if (m) {
      liste.push(
        { espace: 'budget', n: m.postes_depasses, texte: pluriel(m.postes_depasses, 'poste du budget dépassé', 'postes du budget dépassés'), lien: budget, action: 'Voir' },
        { espace: 'budget', n: m.partenaires_a_relancer, texte: pluriel(m.partenaires_a_relancer, 'partenaire à relancer', 'partenaires à relancer'), lien: `${budget}#partenaires`, action: 'Relancer' },
        { espace: 'budget', n: m.contreparties_dues, texte: pluriel(m.contreparties_dues, 'contrepartie due à un partenaire', 'contreparties dues à des partenaires'), lien: `${budget}#partenaires`, action: 'Voir' },
      )
    }
    return liste.filter(l => l.n > 0 && ouvre(l.espace))
  })
  const de = (espace: Espace) => taches.value.filter(t => t.espace === espace)

  return { tableau, jour, point, moyens, charge, erreur, taches, de, charger, pluriel }
}
