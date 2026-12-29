/* Pont entre les outils Bibou et le site, réglé par reglages.js, chargé en dernier par chaque index.html.
 * Il ne modifie aucun fichier des outils.
 * Papeterie : ?doc=registre dans l'adresse présélectionne ce document. Après « Commander », la page va sur
 *   <retour>?outil=papeterie&ref=<numéro> ; la commande se lit dans localStorage['papeterie-bibou-commandes-1'].
 * Mockups : un bouton « Mettre au panier » remplit localStorage['bibou-pont-tenue'], puis va sur <retour>?outil=mockups.
 */
(() => {
  const C = window.BIBOU_PONT || {};
  const $ = i => document.getElementById(i), q = new URLSearchParams(location.search);
  const aller = p => location.assign(C.retour + '?' + new URLSearchParams(p));
  const lire = k => { try { return JSON.parse(localStorage.getItem(k)); } catch { return null; } };

  if (C.accueil) {
    const a = Object.assign(document.createElement('a'), { className: 'b', href: C.accueil, textContent: 'Retour à la boutique' });
    a.style.cssText = 'text-decoration:none;margin-left:auto'; (document.querySelector('header .actions') || document.querySelector('header .in') || document.querySelector('header'))?.append(a);
  }

  if (window.Papeterie) {
    const doc = q.get('doc'), CLE = 'papeterie-bibou-commandes-1', premiere = () => lire(CLE)?.liste?.[0]?.id || '';
    if (Documents.par[doc]) for (const id of ['p-nouveau', 'p-exemple']) $(id)?.addEventListener('click', () => {
      const e = Papeterie.etat; e.choix = [doc]; if (id === 'p-exemple') { e.doc = doc; Papeterie.remplir(); Papeterie.dessiner(); }
    });
    if (!C.retour) return;
    let avant = '';
    $('k-ok').addEventListener('click', () => { avant = premiere(); }, true);
    $('k-ok').addEventListener('click', () => { const id = premiere(); if (id && id !== avant) aller({ outil: 'papeterie', ref: id }); });
    return;
  }

  const zone = $('commande');
  if (C.retour && zone) {
    const b = Object.assign(document.createElement('button'), { type: 'button', className: 'b fort', textContent: 'Mettre au panier' });
    const mot = Object.assign(document.createElement('p'), { className: 'petit' }); mot.setAttribute('role', 'status');
    b.onclick = () => {
      const etat = lire('mockups-bibou-1'), quantite = Math.round(+$('qte')?.value);
      if (!etat) return void (mot.textContent = 'Ce navigateur bloque la mémoire : copiez plutôt le résumé.');
      if (!(quantite >= 1 && quantite <= 500)) return void (mot.textContent = 'La quantité va de 1 à 500.');
      const { P, ...reste } = etat;
      try { localStorage.setItem('bibou-pont-tenue', JSON.stringify({ v: 1, quantite, etat: { ...reste, P: { [etat.produit]: P[etat.produit] } } })); }
      catch { return void (mot.textContent = 'La mémoire de ce navigateur est pleine : prenez un logo plus léger.'); }
      aller({ outil: 'mockups' });
    };
    zone.after(b, mot);
  }
})();
