import type { SaisieAnnonce } from '~/types/professionnels'

/** Une annonce en cours d'écriture ; un champ facultatif laissé vide part à « null ». */
export function useSaisieAnnonce() {
  const vide = (): SaisieAnnonce => ({
    type: 'emploi', titre: '', structure: '', lieu: '', description: '', contact: '', contrat: '',
    cout_fcfa: null, debut_le: null, date_limite: '', metiers: [],
  })
  const saisie = ref<SaisieAnnonce>(vide())
  const reprendre = (a?: SaisieAnnonce) => {
    const modele = vide()
    if (a) for (const cle of Object.keys(modele)) Object.assign(modele, { [cle]: a[cle as keyof SaisieAnnonce] })
    saisie.value = { ...modele, metiers: [...modele.metiers] }
  }
  const corps = () => ({
    ...saisie.value,
    cout_fcfa: typeof saisie.value.cout_fcfa === 'number' ? saisie.value.cout_fcfa : null,
    debut_le: saisie.value.debut_le || null,
  })
  return { saisie, reprendre, corps }
}
