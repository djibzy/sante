/* Réglages du site pour les outils. Ce fichier appartient au site : une mise à jour des outils ne le remplace jamais.
 * retour : page du site qui reprend une création dans le panier. Vide : les outils restent en mode essai.
 * accueil : adresse du lien « Retour à la boutique ». Vide : pas de lien.
 */
window.BIBOU_PONT = { retour: '/reprise-outil', accueil: location.pathname.startsWith('/outils/papeterie') ? '/univers/papeterie' : '/' };
/* « Voir comme » (docs/simulation.md) : cet onglet joue un personnage. Ce que l'outil garde reste dans
 * l'onglet, loin des vraies créations de l'appareil, et le bandeau le rappelle. */
(() => {
  let personnage = null;
  try { personnage = sessionStorage.getItem('simulation'); } catch { /* mémoire bloquée */ }
  if (!personnage) return;
  const memoire = sessionStorage;
  Object.defineProperty(window, 'localStorage', { configurable: true, get: () => memoire });
  const bandeau = document.createElement('p');
  bandeau.setAttribute('role', 'note');
  bandeau.innerHTML = '<strong>Simulation.</strong> Tout est inventé, rien n’est envoyé.';
  bandeau.style.cssText = 'margin:0;padding:10px 16px;background:#3b1d6e;color:#fff;font:400 15px/1.35 system-ui,sans-serif';
  document.body.prepend(bandeau);
})();
/* Un prix vide affiche « Prix donné avant de commencer. ». whatsapp : numéro sans + ni espace. */
window.PAPETERIE_CONFIG = {
  whatsapp: '',
  prix: { texte: '', creation: '', redessin: '', reproduction: '', impression: '', livre: '' },
};
/* « Numéro vérifié par l'équipe » n'est pas au client : cochée, cette case retire la mention SPÉCIMEN
 * d'une ordonnance ou d'un certificat. Elle est cachée ici, sans modifier l'outil. */
(() => {
  const ligne = document.getElementById('verifie')?.closest('label');
  if (!ligne) return;
  ligne.style.display = 'none';
  const aide = ligne.nextElementSibling;
  if (aide?.classList.contains('aide')) {
    aide.textContent = 'Tant que notre équipe n’a pas vérifié ce numéro, les ordonnances, certificats, demandes d’examens, fiches de référence et cachets sortent avec la mention SPÉCIMEN.';
  }
})();
/* ?produit=tasse ouvre l'outil des blouses et objets sur cet article, &modele=4 sur la blouse n° 4. */
addEventListener('load', () => {
  const q = new URLSearchParams(location.search), produit = q.get('produit'), modele = Number(q.get('modele'));
  if (!location.pathname.startsWith('/outils/mockups') || !/^[a-z]+$/.test(produit || '')) return;
  const vignette = produit === 'photo' ? 'photos/vignette.jpg' : `modeles/${produit}_vignette.jpg`;
  document.querySelector(`#produits img[src="${vignette}"]`)?.closest('button').click();
  if (modele) [...document.querySelectorAll('#modeles .grilleM button')].find((b) => b.textContent.includes(`N° ${modele},`))?.click();
});
/* Papeterie : ?doc=affiche&type=mains choisit aussi le type, dès que le document s'ouvre. */
addEventListener('load', () => {
  const q = new URLSearchParams(location.search), type = q.get('type'), zone = document.getElementById('opts');
  if (!type || !zone || !window.Papeterie) return;
  const guet = new MutationObserver(() => {
    const choix = document.getElementById(`o-${q.get('doc')}-type`);
    if (!choix) return;
    guet.disconnect();
    if (choix.value === type || ![...choix.options].some((o) => o.value === type)) return;
    choix.value = type;
    choix.dispatchEvent(new Event('input', { bubbles: true }));
  });
  guet.observe(zone, { childList: true });
});
/* Papeterie : la commande arrive maintenant au panier. Ce que l'outil gardait seulement sur l'appareil
 * (service, modification, rappel, newsletter) mène à la page de contact ou se cache. */
addEventListener('load', () => {
  if (!location.pathname.startsWith('/outils/papeterie')) return;
  const ok = document.getElementById('k-ok'), aide = document.querySelector('#d-commande form > p.aide');
  if (ok) ok.textContent = 'Continuer vers le panier';
  if (aide) aide.textContent = 'Rien n’est commandé à cette étape : vous vérifiez votre création, puis vous la mettez au panier.';
  for (const id of ['i-rappels', 'i-nouvelles']) document.getElementById(id)?.closest('label').style.setProperty('display', 'none');
  document.addEventListener('click', (e) => {
    if (!e.target.closest?.('[data-service], #b-modif, #c-liste [data-x]')) return;
    e.preventDefault();
    e.stopImmediatePropagation();
    location.assign('/contact');
  }, true);
});
/* Papeterie, client déjà venu : l'outil rouvre son dernier écran sans lire ?doc. On lui garde son logo et
 * ses coordonnées, et l'outil démarre sur le document choisi dans la boutique. */
(() => {
  const doc = new URLSearchParams(location.search).get('doc'), cle = 'papeterie-bibou-1';
  if (!location.pathname.startsWith('/outils/papeterie') || !/^[a-z]+$/.test(doc || '')) return;
  try {
    const etat = JSON.parse(localStorage.getItem(cle));
    if (!etat || etat.ecran === 'accueil' || !etat.D?.[doc]) return;
    localStorage.setItem(cle, JSON.stringify({ ...etat, doc, choix: [doc], ecran: 'atelier', vue: 'document' }));
  } catch { /* rien d'enregistré, ou mémoire bloquée */ }
})();
/* Papeterie : sur téléphone, la zone d'aperçu reste limitée à 900 px par l'outil. Un document haut en
 * débordait, et le formulaire recouvrait le bouton « Commander ». */
if (location.pathname.startsWith('/outils/papeterie')) {
  document.head.append(Object.assign(document.createElement('style'), {
    textContent: '@media (max-width: 1000px) { main .scene { max-height: none } }',
  }));
}
