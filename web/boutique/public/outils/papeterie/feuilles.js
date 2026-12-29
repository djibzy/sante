/* Des pages aux feuilles : format réel, planche A4 à découper, ou fichier d'imprimeur (fond perdu
   et traits de coupe). Puis PDF, SVG pour Illustrator et impression directe. */
(() => {
const { Page, preparer, f, PT } = Moteur;
let uid = 0;
const clip = (x, y, w, h, corps, rx) => { const i = 'k' + (++uid); return `<clipPath id="${i}"><rect x="${f(x)}" y="${f(y)}" width="${f(w)}" height="${f(h)}"${rx ? ` rx="${rx}"` : ''}/></clipPath><g clip-path="url(#${i})">${corps}</g>`; };
const blanc = (x, y, w, h) => `<rect x="${f(x)}" y="${f(y)}" width="${f(w)}" height="${f(h)}" fill="#ffffff"/>`;
const trait = (a, b, c, d, col = '#000000', e = .1) => `<line x1="${f(a)}" y1="${f(b)}" x2="${f(c)}" y2="${f(d)}" stroke="${col}" stroke-width="${e}"/>`;

/* Pages d'un exemplaire. Un document de prescripteur porte SPÉCIMEN tant que l'équipe n'a pas
   vérifié le numéro d'inscription à l'Ordre : même règle que la boutique. */
function pages(S0, id, d, i = 0) {
  const doc = Documents.par[id], mo = Modeles.liste[S0.modele], S = preparer(mo.carte && id !== 'visite' ? { ...S0, modele: mo.base } : S0), ps = doc.pages(S, d, i);
  if (id !== 'cachet') signer(ps, doc, d, S);
  if (d.coins === 'ronds') ps.forEach(p => { p.rayon = 6; });
  if (Documents.controle(id, d) && !S.verifie) ps.forEach(p => { const petit = p.L < 80, pt = p.L * .19 / PT; p.o.push(`<g transform="translate(${p.L / 2} ${p.H / 2}) rotate(${p.H < p.L ? -20 : petit ? -35 : -52})" fill-opacity="${petit ? .4 : .13}">`); p.t('SPÉCIMEN', 0, pt * PT * .34, pt, { f: 'B', a: 'middle', c: '#d72638' }); p.o.push('</g>'); });
  return ps;
}
/* Signature de la maison : petite, verticale, au bord du papier, sur chaque feuille ou au verso des
   cartes. Elle reste quand le client imprime ailleurs. Vide dans PAPETERIE_CONFIG : aucune signature. */
const MARQUE = window.PAPETERIE_CONFIG?.signature ?? 'Création YASAL SANTE';
function signer(ps, doc, d, S) {
  if (!MARQUE) return; for (const p of doc.rv ? ps.slice(-1) : ps) {
    const { L, H } = p, m = Math.min(L, H); if (m < 30 && L < 60) continue; const pt = m > 190 ? 5.4 : m > 100 ? 4.8 : m > 45 ? 4 : 3.4, l = p.lg(MARQUE, pt, 'S'), r = pt * PT * .62, w = l + 3 * r + 1.6, g = doc.signature?.(d) || 'droite', b = m > 190 ? 5.2 : m > 100 ? 3.8 : d.type === 'poche' || m <= 42 ? 1.9 : 2.7, x = g === 'gauche' ? b : L - b;
    p.g(`translate(${f(x)} ${f(H / 2 + w / 2)}) rotate(-90)`, () => { p.r(0, -r * 1.25, w, r * 2.5, '#ffffff', { rx: r * 1.25 }); p.c(.8 + r, 0, r, '#5f5f5a'); p.d(`M${f(.8 + r * .5)} ${f(-r * .55)}L${f(.8 + r)} ${f(r * .05)}L${f(.8 + r * 1.5)} ${f(-r * .55)}M${f(.8 + r)} ${f(r * .05)}V${f(r * .62)}`, null, { t: '#ffffff', e: r * .3 }); p.t(MARQUE, .8 + 2.6 * r, pt * PT * .34, pt, { f: 'S', c: '#5f5f5a' }); });
  }
}
const vue = (p, cls = '') => `<svg class="${cls}${p.rayon ? ' ronds' : ''}" viewBox="0 0 ${p.L} ${p.H}" xmlns="http://www.w3.org/2000/svg" role="img">${p.rayon ? clip(0, 0, p.L, p.H, blanc(0, 0, p.L, p.H) + p.svg(), p.rayon) : blanc(0, 0, p.L, p.H) + p.svg()}</svg>`;

function composer(S, id, d, mode, n) {
  const [dL, dH] = Documents.taille(id, S, d), doc = { ...Documents.par[id], L: dL, H: dH }, out = []; S = { ...S, exemple: false };
  n = Math.max(1, Math.min(100, Math.round(+n) || 1));
  if (mode === 'imprimeur') {
    const m = 10; for (let i = 0; i < n; i++) pages(S, id, d, i).forEach((p, j) => {
      const { L, H } = p, W = L + 2 * m, V = H + 2 * m, leg = new Page(W, V, preparer(S)); leg.t(`${doc.nom}, ${j ? 'verso' : 'recto'}, ${L} × ${H} mm, fond perdu 3 mm${p.rayon ? ', trait magenta : découpe à coins ronds' : ''}`, m + 6, 4, 6, { max: L - 12 });
      let t = ''; for (const x of [m, m + L]) t += trait(x, 0, x, 6) + trait(x, V - 6, x, V); for (const y of [m, m + H]) t += trait(0, y, 6, y) + trait(W - 6, y, W, y);
      for (const v of doc.plis?.(d)?.[j] || []) t += trait(m + v, 1, m + v, 6, '#d72638') + trait(m + v, V - 6, m + v, V - 1, '#d72638');
      if (doc.pli) t += trait(m + L / 2, 1, m + L / 2, 6, '#d72638') + trait(m + L / 2, V - 6, m + L / 2, V - 1, '#d72638');
      if (doc.couverture && i && !j) return;
      out.push({ L: W, H: V, svg: blanc(0, 0, W, V) + `<g transform="translate(${m} ${m})">${clip(-3, -3, L + 6, H + 6, blanc(-3, -3, L + 6, H + 6) + p.svg())}</g>` + (p.rayon ? `<rect x="${m}" y="${m}" width="${L}" height="${H}" rx="${p.rayon}" fill="none" stroke="#ff00ff" stroke-width=".2"/>` : '') + t + leg.svg(), coupe: [m, m, L, H] });
    });
    return out;
  }
  const libre = mode === 'a4' && Math.max(doc.L, doc.H) < 290;
  if (!libre) {
    for (let i = 0; i < n; i++) pages(S, id, d, i).forEach((p, j) => { if (doc.couverture && i && !j) return; out.push({ L: p.L, H: p.H, svg: blanc(0, 0, p.L, p.H) + clip(0, 0, p.L, p.H, p.svg(), p.rayon) }); });
    return out;
  }
  const essai = ([W, V]) => ({ W, V, c: Math.floor(W / doc.L + .001), r: Math.floor(V / doc.H + .001) });
  const g = [[210, 297], [297, 210]].map(essai).sort((a, b) => b.c * b.r - a.c * a.r)[0], par = g.c * g.r, x0 = (g.W - g.c * doc.L) / 2, y0 = (g.V - g.r * doc.H) / 2;
  const total = doc.num ? n : Math.max(1, Math.ceil(n / par)) * par, faces = doc.rv ? 2 : 1;
  for (let s = 0; s < Math.ceil(total / par); s++) for (let j = 0; j < faces; j++) {
    let c = blanc(0, 0, g.W, g.V), memo = null;
    for (let k = 0; k < par && s * par + k < total; k++) { const p = (doc.num || !memo ? (memo = pages(S, id, d, s * par + k)) : memo)[j]; let col = k % g.c; if (j) col = g.c - 1 - col; c += `<g transform="translate(${f(x0 + col * doc.L)} ${f(y0 + Math.floor(k / g.c) * doc.H)})">${clip(0, 0, p.L, p.H, p.svg(), p.rayon)}</g>`; }
    const tx = Math.min(5, x0 - .5), ty = Math.min(5, y0 - .5), gris = '#6b6b66';
    for (let a = 0; a <= g.c; a++) { const x = x0 + a * doc.L; if (ty > 2) c += trait(x, y0 - ty, x, y0 - 1, gris) + trait(x, g.V - y0 + 1, x, g.V - y0 + ty, gris); else if (a && a < g.c) c += trait(x, 0, x, 4, gris) + trait(x, g.V - 4, x, g.V, gris); }
    for (let b = 0; b <= g.r; b++) { const y = y0 + b * doc.H; if (tx > 2) c += trait(x0 - tx, y, x0 - 1, y, gris) + trait(g.W - x0 + 1, y, g.W - x0 + tx, y, gris); else if (b && b < g.r) c += trait(0, y, 4, y, gris) + trait(g.W - 4, y, g.W, y, gris); }
    out.push({ L: g.W, H: g.V, svg: c });
  }
  return out;
}

async function pdf(feuilles, titre, progres) {
  const { jsPDF } = window.jspdf, F0 = feuilles[0], or = s => s.L > s.H ? 'landscape' : 'portrait';
  const doc = new jsPDF({ unit: 'mm', format: [F0.L, F0.H], orientation: or(F0), compress: true, putOnlyUsedFonts: true }); doc.setProperties({ title: titre, creator: 'Papeterie Bibou' });
  for (const [k, v] of Object.entries(POLICES)) { doc.addFileToVFS(k + '.ttf', v); doc.addFont(k + '.ttf', k, 'normal'); }
  const hote = document.createElement('div'); hote.style.cssText = 'position:absolute;left:-9999px;top:0;width:10px;height:10px;overflow:hidden'; document.body.append(hote);
  try { for (const [i, s] of feuilles.entries()) {
    if (i) doc.addPage([s.L, s.H], or(s)); hote.innerHTML = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${s.L} ${s.H}" width="${s.L}" height="${s.H}">${s.svg}</svg>`;
    await doc.svg(hote.firstChild, { x: 0, y: 0, width: s.L, height: s.H });
    if (s.coupe) { const [x, y, w, h] = s.coupe, u = 1 / PT, pc = doc.internal.getCurrentPageInfo().pageContext, bx = e => ({ bottomLeftX: (x - e) * u, bottomLeftY: (s.H - y - h - e) * u, topRightX: (x + w + e) * u, topRightY: (s.H - y + e) * u }); pc.trimBox = bx(0); pc.bleedBox = bx(3); }
    progres?.(i + 1, feuilles.length);
  } } finally { hote.remove(); }
  return doc.output('blob');
}
const NOMS = { AsapR: ['Asap', 400], AsapS: ['Asap', 600], AsapB: ['Asap', 700], LatoR: ['Lato', 400], LatoS: ['Lato', 700], LatoB: ['Lato', 900], PlayB: ['Playfair Display', 700] };
/* Fichier SVG, textes modifiables, avec 3 mm de fond perdu (polices : dossier 4_Polices). */
const svgAtelier = p => `<svg xmlns="http://www.w3.org/2000/svg" viewBox="-3 -3 ${p.L + 6} ${p.H + 6}" width="${p.L + 6}mm" height="${p.H + 6}mm">${blanc(-3, -3, p.L + 6, p.H + 6)}${p.svg()}</svg>`.replace(/font-family="(\w+)"/g, (m, k) => NOMS[k] ? `font-family="${NOMS[k][0]}" font-weight="${NOMS[k][1]}"` : m);

function imprimer(feuilles) {
  const z = document.getElementById('impression'), st = document.getElementById('page-impression'); const F0 = feuilles[0];
  st.textContent = `@page{size:${F0.L}mm ${F0.H}mm;margin:0}`; z.innerHTML = feuilles.map(s => `<svg viewBox="0 0 ${s.L} ${s.H}" style="width:${s.L}mm;height:${s.H - .1}mm">${s.svg}</svg>`).join('');
  setTimeout(() => window.print(), 250);
}
window.Feuilles = { pages, vue, composer, pdf, svgAtelier, imprimer, clip, blanc };
})();
