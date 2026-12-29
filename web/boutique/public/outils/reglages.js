/* Réglages du site pour les outils. Ce fichier appartient au site : une mise à jour des outils ne le remplace jamais.
 * retour : page du site qui reprend une création dans le panier. Vide : les outils restent en mode essai.
 * accueil : adresse du lien « Retour à la boutique ». Vide : pas de lien.
 */
window.BIBOU_PONT = { retour: '', accueil: location.pathname.startsWith('/outils/papeterie') ? '/univers/papeterie' : '/' };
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
