import type { Genre } from '~/utils/mannequin'

// Mannequin femme ou homme : choisi une fois, gardé sur le téléphone, repris sur toutes les
// pages. Le serveur affiche la femme ; le choix gardé s'applique une fois la page affichée.
const CLE = 'bibou-mannequin'
export function useGenre() {
  const genre = useState<Genre>('genre-mannequin', () => 'femme')
  onMounted(() => {
    try {
      const garde = localStorage.getItem(CLE)
      if (garde === 'femme' || garde === 'homme') genre.value = garde
    } catch { /* navigation privée */ }
  })
  function choisir(valeur: Genre) {
    genre.value = valeur
    try { localStorage.setItem(CLE, valeur) } catch { /* navigation privée */ }
  }
  return { genre, choisir }
}
