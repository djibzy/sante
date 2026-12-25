/** Les trois façons d'entrer dans Campagnes, dites pareil à l'accueil et dans la demande d'espace. */
export const PROFILS: { cle: 'benevole' | 'partenaire' | 'equipe'; nom: string; accroche: string; aide: string; geste: string; scene: Scene }[] = [
  { cle: 'benevole', nom: 'Bénévole', accroche: 'Vous êtes bénévole', aide: 'Je prends des missions sur le terrain et je partage les messages.', geste: 'Devenir bénévole', scene: 'stand' },
  { cle: 'partenaire', nom: 'Partenaire', accroche: 'Vous soutenez', aide: 'Ma structure aide une campagne et suit ses résultats.', geste: 'Devenir partenaire', scene: 'partenaire' },
  { cle: 'equipe', nom: 'Membre de l\'équipe', accroche: 'Vous organisez', aide: 'Je prépare et je pilote une campagne.', geste: 'Rejoindre l\'équipe', scene: 'equipe' },
]
