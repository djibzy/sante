/* Mises en situation : les documents posés sur un bureau, à la même échelle, vus du dessus.
   Un seul SVG (en mm), donc net à toute taille et exportable en image. */
(() => {
const { f, melange } = Moteur, { clip, blanc } = Feuilles;
const defs = `<defs><filter id="om" x="-20%" y="-20%" width="150%" height="150%"><feGaussianBlur stdDeviation="5"/></filter><filter id="op" x="-20%" y="-20%" width="150%" height="150%"><feGaussianBlur stdDeviation="1.4"/></filter>
<linearGradient id="lum" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".5"/><stop offset=".55" stop-color="#fff" stop-opacity="0"/><stop offset="1" stop-color="#3a2a18" stop-opacity=".22"/></linearGradient>
<linearGradient id="met" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#f7f8f9"/><stop offset=".5" stop-color="#b9bec4"/><stop offset="1" stop-color="#7d848c"/></linearGradient>
<linearGradient id="pli" x1="0" x2="1"><stop offset="0" stop-color="#000" stop-opacity="0"/><stop offset=".48" stop-color="#000" stop-opacity=".13"/><stop offset=".52" stop-color="#fff" stop-opacity=".4"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
<linearGradient id="dos" x1="0" x2="1"><stop offset="0" stop-color="#000" stop-opacity=".35"/><stop offset=".6" stop-color="#000" stop-opacity=".05"/><stop offset=".75" stop-color="#000" stop-opacity=".22"/><stop offset="1" stop-color="#000" stop-opacity="0"/></linearGradient></defs>`;
/* Un document posé : centre (x,y), angle, pile = nombre de feuilles visibles dessous. */
function pose(corps, L, H, x, y, a, o = {}) {
  const rx = o.rayon ? ` rx="${o.rayon}"` : '';
  const e = o.epais || 0; let s = `<g transform="translate(${x} ${y}) rotate(${a}) scale(${o.k || 1}) translate(${-L / 2} ${-H / 2})">`;
  s += `<rect x="${3 + e}" y="${5 + e}" width="${L}" height="${H}"${rx} fill="#2a1c0e" opacity=".34" filter="url(#om)"/><rect x="${.8 + e}" y="${1.2 + e}" width="${L}" height="${H}"${rx} fill="#2a1c0e" opacity=".38" filter="url(#op)"/>`;
  for (let i = e; i > 0; i -= .7) s += `<rect x="${f(i)}" y="${f(i)}" width="${L}" height="${H}"${rx} fill="${Math.round(i / .7) % 2 ? '#e9e6df' : '#cfcbc2'}"/>`;
  s += clip(0, 0, L, H, blanc(0, 0, L, H) + corps, o.rayon);
  if (o.dos) s += `<rect width="15" height="${H}" fill="url(#dos)"/>`; if (o.colle) s += `<rect width="${L}" height="4.5" fill="${o.colle}"/><rect y="4.5" width="${L}" height="1.2" fill="#000" opacity=".12"/>`; if (o.pli) s += `<rect x="${L / 2 - 9}" width="18" height="${H}" fill="url(#pli)"/>`;
  return s + '</g>';
}
function stylo(x, y, a, c) { return `<g transform="translate(${x} ${y}) rotate(${a})"><rect x="2" y="3" width="142" height="9" rx="4.5" fill="#2a1c0e" opacity=".35" filter="url(#op)"/><path d="M0 4.5L13 1V8Z" fill="url(#met)"/><rect x="12" width="100" height="9" rx="2" fill="${c}"/><rect x="12" y="1.4" width="100" height="1.6" fill="#fff" opacity=".4"/><rect x="72" width="3" height="9" fill="url(#met)"/><rect x="112" y=".6" width="28" height="7.8" rx="3.9" fill="url(#met)"/><rect x="92" y="-1.6" width="42" height="2.4" rx="1.2" fill="url(#met)"/></g>`; }
function stetho(c) {
  const t = 'M812 62C742 40 700 96 744 142S858 196 838 262S742 300 748 352';
  return `<g fill="none" stroke-linecap="round"><path d="${t}" stroke="#2a1c0e" stroke-width="10" opacity=".3" filter="url(#op)" transform="translate(3 5)"/><path d="${t}" stroke="${c}" stroke-width="8.5"/><path d="${t}" stroke="#fff" stroke-width="1.6" opacity=".35" transform="translate(-1.6 -1.6)"/></g><circle cx="751" cy="378" r="25" fill="#2a1c0e" opacity=".4" filter="url(#op)" transform="translate(3 5)"/><circle cx="751" cy="378" r="25" fill="url(#met)"/><circle cx="751" cy="378" r="20.5" fill="#eef0f2" stroke="#8b9299" stroke-width=".8"/><circle cx="751" cy="378" r="15" fill="none" stroke="#c3c8cd" stroke-width=".8"/><rect x="744.5" y="346" width="10" height="9" rx="2" fill="url(#met)"/>`;
}
function scene(genre, S, id, D) {
  const S1 = Moteur.preparer({ ...S, verifie: true }), plein = { ...S, verifie: true, exemple: true }, vide = { ...plein, exemple: false };
  const P = (i, n = 0, e = plein) => Feuilles.pages(e, i, D[i])[n];
  const fond = melange(S.c1, '#efe7da', .8), L = 780, H = 520;
  const objets = { registre: { epais: 9, dos: 1 }, ordonnance: { epais: 7, colle: S1.c1 }, examens: { epais: 6, colle: S1.c1 }, certificat: { epais: 6, colle: S1.c1 }, reference: { epais: 6, colle: S1.c1 }, recu: { epais: 6 }, facture: { epais: 6, colle: S1.c1 }, commande: { epais: 6, colle: S1.c1 }, visite: { epais: 5 }, rendezvous: { epais: 5 }, vaccination: { pli: 1 }, entete: { epais: 2.1 }, dossier: { epais: 1.4 }, fiche: { epais: 1.4 }, resultats: { epais: 6, colle: S1.c1 }, cartesante: { epais: 5 }, suivi: { pli: 1 }, enveloppe: { epais: 2.1 } };
  const o = (i, x, y, a, n = 0, e, plus = {}) => { const p = P(i, n, e); return pose(p.svg(), p.L, p.H, x, y, a, { ...objets[i], rayon: p.rayon, ...plus }); };
  let s = `<rect width="${L}" height="${H}" fill="${fond}"/><rect width="${L}" height="${H}" fill="url(#lum)"/>`;
  if (genre === 'ensemble') {
    s += o('registre', 118, 108, -9, 0) + o('enveloppe', 120, 292, 7) + o('entete', 338, 214, 3) + o('vaccination', 176, 436, -5, 1) + o('ordonnance', 540, 178, -4) + o('recu', 412, 440, -4)
      + stetho(S1.e1) + o('visite', 575, 372, 9, 0) + o('visite', 640, 424, -6, 1, plein, { epais: 0 }) + o('rendezvous', 562, 470, -3, 1, plein, { epais: 0 }) + stylo(448, 330, -24, S1.c2);
  } else {
    const [dL, dH] = Documents.taille(id, S, D[id]), d = { ...Documents.par[id], L: dL, H: dH }; const deux = d.rv || d.couverture, k = Math.min(deux ? 330 / d.L : 400 / d.L, (deux ? 380 : 400) / d.H, 3.4);
    if (deux) s += o(id, 238, 210, -6, 0, plein, { k }) + o(id, 540, 316, 5, 1, plein, { k, epais: d.couverture ? 9 / k : 0 });
    else s += o(id, 262, 262, -7, 0, vide, { k: k * .94 }) + o(id, 490, 268, 4, 0, plein, { k });
    s += stylo(deux ? 70 : 596, deux ? 470 : 470, deux ? -12 : -38, S1.c2);
  }
  return { L, H, svg: defs + s };
}
/* Image PNG de la scène : les polices sont incorporées, une image SVG n'a pas accès à la page. */
async function png(sc, manuscrit, W = 2400, H = 1600) {
  const css = Object.entries(POLICES).filter(([k]) => sc.svg.includes(`"${k}"`)).map(([k, v]) => `@font-face{font-family:${k};src:url(data:font/ttf;base64,${v})}`).join('') + `@font-face{font-family:Manuscrit;src:url(${manuscrit})}`;
  const src = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${sc.L} ${sc.H}" width="${W}" height="${H}"><style>${css}</style>${sc.svg}</svg>`, u = URL.createObjectURL(new Blob([src], { type: 'image/svg+xml' })), im = new Image();
  await new Promise((r, j) => { im.onload = r; im.onerror = () => j(new Error('image')); im.src = u; }); await new Promise(r => setTimeout(r, 300));
  const c = document.createElement('canvas'); c.width = W; c.height = H; c.getContext('2d').drawImage(im, 0, 0, W, H); URL.revokeObjectURL(u); return new Promise(r => c.toBlob(r, 'image/png'));
}
window.Scene = { scene, png };
})();
